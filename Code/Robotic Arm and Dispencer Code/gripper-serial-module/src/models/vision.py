"""
AprilTag vision: reads the USB camera on the claw and, when asked, moves the arm to a tag.

Nothing moves on its own. "plan" works out a move and returns it; "go" runs that exact plan.
"plan" also resets the wrist zero to home, like saving or running a preset on the dashboard does.

Config (a generic component):
  {"name": "vision", "api": "rdk:component:generic",
   "model": "the-grippers:gripper-serial-module:apriltag-vision",
   "attributes": {"arm": "arm-esp", "tag_size_mm": 23.8}}
Optional: camera ("/dev/video0" or a /dev/v4l/by-id/ path; default: first USB camera), standoff_mm (50),
limits ({"SH": [-100, 100], "EL": [-100, 100], "PITCH": [-45, 45]}, keep equal to the firmware's config.h).
"plan" and "go" also need every measurement listed in planner.MEASURE.

do_command: {"command": "status"}  {"command": "frame"}  {"command": "plan", "tag": 3}  {"command": "go", "plan_id": 1}
            {"command": "clear"}
"""

import asyncio
import base64
import glob
import os
import re
import statistics
import threading
import time
from typing import Any, ClassVar, Dict, List, Mapping, Optional, Sequence, Tuple

import cv2
from typing_extensions import Self
from viam.components.generic import Generic
from viam.proto.app.robot import ComponentConfig
from viam.proto.common import Geometry, ResourceName
from viam.resource.base import ResourceBase
from viam.resource.easy_resource import EasyResource
from viam.resource.types import Model, ModelFamily
from viam.utils import ValueTypes, struct_to_dict

from .planner import MEASURE, Planner
from .tagpose import TagFinder, draw

WIDTH, HEIGHT = 1280, 720  # the calibration only holds at this size
DETECT_PERIOD_S = 0.1
FRESH_S = 0.7  # a tag not seen for this long is gone
LOOK_S = 0.8  # "plan" watches the tag this long, with the arm still
PLAN_TTL_S = 30.0
STILL = 0.05  # mm or deg
ZERO_SETTLE_S = 0.2  # let telemetry catch up with a new zero


def find_camera(path: Optional[str]) -> str:
    """The /dev/videoN to open."""
    if path:
        return os.path.realpath(path)
    cams = sorted(glob.glob("/dev/v4l/by-id/*-video-index0"))
    if not cams:
        raise OSError("no USB camera found")
    return os.path.realpath(cams[0])


class Camera:
    """Background thread: newest frame, newest tags, and a short history of tag positions."""

    def __init__(self, path: Optional[str], finder: TagFinder, logger):
        self.path, self.finder, self.log = path, finder, logger
        self.error = "starting"
        self._lock = threading.Lock()
        self._frame = None
        self._tags: Dict[int, dict] = {}
        self._time = 0.0
        self._history: List[Tuple[float, int, Any]] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="apriltag-camera", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=3)

    def _open(self):
        dev = find_camera(self.path)
        m = re.fullmatch(r"/dev/video(\d+)", dev)
        if not m:
            raise OSError(f"{dev} is not a /dev/videoN camera")
        cap = cv2.VideoCapture(int(m.group(1)), cv2.CAP_V4L2)
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
        cap.set(cv2.CAP_PROP_FPS, 15)
        if not cap.isOpened():
            cap.release()
            raise OSError(f"cannot open {dev} (unplugged, or in use by another program or Viam camera?)")
        return cap

    def _run(self) -> None:
        while not self._stop.is_set():
            cap = None
            try:
                cap = self._open()
                self._read(cap)
            except Exception as e:  # keep retrying: the cable may come back
                if str(e) != self.error:
                    self.log.warning("camera: %s", e)
                self.error = str(e) or type(e).__name__
            finally:
                if cap is not None:
                    cap.release()
            self._stop.wait(2.0)

    def _read(self, cap) -> None:
        next_detect = 0.0
        while not self._stop.is_set():
            ok, frame = cap.read()
            now = time.monotonic()
            if not ok:
                raise OSError("the camera stopped sending frames")
            if frame.shape[:2] != (HEIGHT, WIDTH):
                raise OSError(f"the camera gave {frame.shape[1]}x{frame.shape[0]}, need {WIDTH}x{HEIGHT}")
            if now < next_detect:
                continue  # still read every frame, so the next one isn't stale
            next_detect = now + DETECT_PERIOD_S
            self.process(frame, now)

    def process(self, frame, now: float) -> None:
        tags = self.finder.find(frame)
        with self._lock:
            self._frame, self._tags, self._time, self.error = frame, tags, now, ""
            self._history = [h for h in self._history if now - h[0] < 3.0]
            self._history += [(now, i, t["tvec"]) for i, t in tags.items()]

    def live(self) -> bool:
        return not self.error and time.monotonic() - self._time < 2.0

    def recent(self) -> Dict[int, Any]:
        """{tag id: newest position} for tags seen in the last FRESH_S."""
        now = time.monotonic()
        with self._lock:
            return {i: p for t, i, p in self._history if now - t < FRESH_S}

    def since(self, t0: float, tag: int) -> List[Any]:
        with self._lock:
            return [p for t, i, p in self._history if i == tag and t >= t0]

    def jpeg(self) -> bytes:
        with self._lock:
            frame, tags = self._frame, self._tags
        if frame is None:
            raise ValueError("no picture yet")
        frame = frame.copy()
        draw(frame, tags)
        ok, buf = cv2.imencode(".jpg", cv2.resize(frame, (640, 360)), [cv2.IMWRITE_JPEG_QUALITY, 60])
        if not ok:
            raise ValueError("could not encode the picture")
        return buf.tobytes()


class AprilTagVision(Generic, EasyResource):
    MODEL: ClassVar[Model] = Model(ModelFamily("the-grippers", "gripper-serial-module"), "apriltag-vision")

    camera: Optional[Camera] = None

    @classmethod
    def validate_config(cls, config: ComponentConfig) -> Tuple[Sequence[str], Sequence[str]]:
        a = struct_to_dict(config.attributes)
        if not isinstance(a.get("arm"), str):
            raise Exception("attribute 'arm' (name of the arm serial-bridge resource) is required")
        size = a.get("tag_size_mm")
        if not isinstance(size, (int, float)) or not size > 0:
            raise Exception("attribute 'tag_size_mm' (side of the BLACK square) is required")
        if "camera" in a and not isinstance(a["camera"], str):
            raise Exception("attribute 'camera' must be a path like /dev/video0")
        Planner(a)  # raises if a measurement is malformed
        return [a["arm"]], []

    @classmethod
    def new(cls, config: ComponentConfig, dependencies: Mapping[ResourceName, ResourceBase]) -> Self:
        self = super().new(config, dependencies)
        a = struct_to_dict(config.attributes)
        self.arm = {rn.name: res for rn, res in dependencies.items()}[a["arm"]]
        self.planner = Planner(a)
        self._plan: Optional[Dict[str, Any]] = None
        self._plan_count = 0
        self._busy = asyncio.Lock()
        self.camera = Camera(a.get("camera"), TagFinder(float(a["tag_size_mm"])), self.logger)
        self.camera.start()
        return self

    async def _arm_stat(self) -> Dict[str, Any]:
        reply = await self.arm.do_command({"command": "status"})
        s = reply.get("status") or {}
        age = s.get("stat_age_s")
        if not s.get("connected") or age is None or age > 0.5:
            raise ValueError("no fresh telemetry from the arm ESP (is it connected?)")
        return s["stat"]

    @staticmethod
    def _moved(a: Sequence[float], b: Sequence[float]) -> bool:
        return any(abs(x - y) > STILL for x, y in zip(a, b))

    async def _make_plan(self, tag: Optional[int]) -> Dict[str, Any]:
        self._plan = None
        if self.planner.missing:
            raise ValueError("not set up yet, missing: " + ", ".join(self.planner.missing))
        if not self.camera.live():
            raise ValueError(f"camera: {self.camera.error or 'no new pictures'}")
        seen = self.camera.recent()
        if tag is None:
            if len(seen) != 1:
                raise ValueError("no tag in view" if not seen else "several tags in view, pick one")
            tag = next(iter(seen))
        elif tag not in seen:
            raise ValueError(f"tag {tag} is not in view")

        # Pitch limits count from home but MOVE counts from zero, so line the two up first (doesn't move the arm).
        # The dashboard's presets do the same.
        reply = await self.arm.do_command({"command": "zero_reset"})
        if not reply.get("ok"):
            raise ValueError(f"could not reset the wrist zero: {reply.get('error', 'no reason given')}")
        await asyncio.sleep(ZERO_SETTLE_S)
        before = (await self._arm_stat())["pos"]
        t0 = time.monotonic()
        await asyncio.sleep(LOOK_S)
        after = (await self._arm_stat())["pos"]
        if self._moved(before, after):
            raise ValueError("the arm is moving, wait until it stops")
        looks = self.camera.since(t0, tag)
        if len(looks) < 3:
            raise ValueError(f"tag {tag} isn't steady in view")
        tvec = [statistics.median(float(p[i]) for p in looks) for i in range(3)]

        move = await asyncio.to_thread(self.planner.plan, tvec, after)
        self._plan_count += 1
        self._plan = {"id": self._plan_count, "tag": tag, "move": move, "pos": list(after), "time": time.monotonic()}
        now = dict(zip(("SH", "EL", "BASE", "PITCH"), after))
        return {"ok": True, "plan_id": self._plan_count, "tag": tag, "move": move, "now": now, "ttl_s": PLAN_TTL_S}

    async def _go(self, plan_id: Any) -> Dict[str, Any]:
        plan, self._plan = self._plan, None  # one use only
        if plan is None or plan_id != plan["id"]:
            raise ValueError("that plan is gone, make a new one")
        if time.monotonic() - plan["time"] > PLAN_TTL_S:
            raise ValueError("that plan is too old, make a new one")
        stat = await self._arm_stat()
        if not stat.get("en"):
            raise ValueError("drivers are disabled, press Enable and plan again")
        if self._moved(plan["pos"], stat["pos"]):
            raise ValueError("the arm moved since the plan was made, make a new one")
        return dict(await self.arm.do_command({"command": "move_all", "targets": plan["move"]}))

    def _status(self) -> Dict[str, Any]:
        live = self.camera.live()
        tags = []
        for tag, tvec in sorted(self.camera.recent().items()) if live else []:
            t = {"id": tag, "camera": [round(float(x), 1) for x in tvec]}
            if "camera_to_claw_mm" in self.planner.v:
                t["claw"] = [round(x, 1) for x in self.planner.from_claw(tvec)]
            tags.append(t)
        return {
            "camera_ok": live,
            "camera_error": "" if live else (self.camera.error or "no new pictures"),
            "tags": tags,
            "missing": {name: MEASURE[name] for name in self.planner.missing},
        }

    async def do_command(
        self, command: Mapping[str, ValueTypes], *, timeout: Optional[float] = None, **kwargs
    ) -> Mapping[str, ValueTypes]:
        name = str(command.get("command", "")).lower()
        if self.camera is None:
            return {"ok": False, "error": "resource is closed"}
        try:
            if name == "status":
                return {"ok": True, "status": self._status()}
            if name == "frame":
                if not self.camera.live():
                    raise ValueError(f"camera: {self.camera.error or 'no new pictures'}")
                jpeg = await asyncio.to_thread(self.camera.jpeg)
                return {"ok": True, "jpeg": base64.b64encode(jpeg).decode()}
            if name == "clear":
                self._plan = None
                return {"ok": True}
            if name in ("plan", "go"):
                if self._busy.locked():
                    raise ValueError("still working on the last request")
                async with self._busy:
                    if name == "go":
                        return await self._go(command.get("plan_id"))
                    tag = command.get("tag")
                    return await self._make_plan(None if tag is None else int(tag))
        except (ValueError, TypeError) as e:
            return {"ok": False, "error": str(e)}
        return {"ok": False, "error": f"unknown command {name!r}"}

    async def get_status(self, *, timeout: Optional[float] = None, **kwargs) -> Mapping[str, ValueTypes]:
        return self._status() if self.camera is not None else {"camera_ok": False}

    async def get_geometries(
        self, *, extra: Optional[Dict[str, Any]] = None, timeout: Optional[float] = None
    ) -> Sequence[Geometry]:
        return []

    async def stop(
        self, *, extra: Optional[Mapping[str, Any]] = None, timeout: Optional[float] = None, **kwargs
    ) -> None:
        self._plan = None
        await self.arm.do_command({"command": "stop"})

    async def close(self):
        cam, self.camera = self.camera, None
        if cam is not None:
            await asyncio.to_thread(cam.close)
