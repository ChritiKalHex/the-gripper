"""
Teleop: reads the Viam input controllers (the USB `gamepad` and the dashboard's `webgamepad`) and drives the two
serial-bridge resources. Last input wins. Runs on the Pi inside the module, so there is no laptop in the loop.

Config (a generic component):
  {"name": "teleop", "api": "rdk:component:generic",
   "model": "the-grippers:gripper-serial-module:teleop",
   "attributes": {"arm": "arm-esp", "dispenser": "dispenser-esp",
                  "sources": ["gamepad", "webgamepad"], "dry_run": true}}
Optional attributes: num_valves (default: how many valves the dispenser has, else 3),
  invert ["ly", ...], trigger_signed (bool), hat_up_is_negative (bool, default true), dry_run (bool).

do_command: {"command":"pad"}  what each controller reports right now (use it to check axes/signs)
            {"command":"status"} / {"command":"set_dry_run","value":false} / {"command":"pause","value":true}
"""
import asyncio
import time
from typing import Any, ClassVar, Dict, List, Mapping, Optional, Sequence, Tuple

from typing_extensions import Self
from viam.components.generic import Generic
from viam.proto.app.robot import ComponentConfig
from viam.proto.common import Geometry, ResourceName
from viam.resource.base import ResourceBase
from viam.resource.easy_resource import EasyResource
from viam.resource.types import Model, ModelFamily
from viam.utils import ValueTypes, struct_to_dict

from . import padhub
from .mapper import SEND_HZ, Mapper

EVENT_TIMEOUT_S = 0.25


def _events_to_tuples(events: Mapping[Any, Any]) -> padhub.Events:
    """viam Controller.get_events() -> {control name: (event type name, value)}"""
    out = {}
    for control, ev in events.items():
        c = getattr(control, "value", control)
        t = getattr(ev.event, "value", ev.event)
        out[str(c)] = (str(t), float(ev.value))
    return out


class Teleop(Generic, EasyResource):
    MODEL: ClassVar[Model] = Model(ModelFamily("the-grippers", "gripper-serial-module"), "teleop")

    _task: Optional["asyncio.Task"] = None

    @classmethod
    def validate_config(cls, config: ComponentConfig) -> Tuple[Sequence[str], Sequence[str]]:
        a = struct_to_dict(config.attributes)
        if not isinstance(a.get("arm"), str):
            raise Exception("attribute 'arm' (name of the arm serial-bridge resource) is required")
        sources = a.get("sources")
        if not isinstance(sources, list) or not sources or not all(isinstance(s, str) for s in sources):
            raise Exception("attribute 'sources' must be a list of input controller names, e.g. [\"gamepad\", \"webgamepad\"]")
        required = [a["arm"], *sources]
        optional = [a["dispenser"]] if isinstance(a.get("dispenser"), str) else []
        return required, optional

    @classmethod
    def new(cls, config: ComponentConfig, dependencies: Mapping[ResourceName, ResourceBase]) -> Self:
        self = super().new(config, dependencies)
        a = struct_to_dict(config.attributes)
        by_name = {rn.name: res for rn, res in dependencies.items()}
        self.sources: Dict[str, Any] = {n: by_name[n] for n in a["sources"] if n in by_name}
        self.arm = by_name.get(a["arm"])
        self.dispenser = by_name.get(a.get("dispenser")) if a.get("dispenser") else None
        self.dry_run = bool(a.get("dry_run", False))
        self.paused = False
        self.invert = [str(x) for x in a.get("invert", [])]
        self.trigger_signed = bool(a.get("trigger_signed", False))
        self.hat_up_is_negative = bool(a.get("hat_up_is_negative", True))
        n_valves = int(a.get("num_valves", 0)) or 3
        self.hub = padhub.PadHub(Mapper(num_valves=n_valves))
        self.dedup = padhub.JogDedup()
        self.raw: Dict[str, padhub.Events] = {}
        self.pads: Dict[str, Any] = {}
        self.recent: List[str] = []
        self.errors = 0
        self._last_err_log = 0.0
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = asyncio.get_event_loop()
        self._task = loop.create_task(self._loop())
        self.logger.info("teleop started: sources=%s dry_run=%s", list(self.sources), self.dry_run)
        return self

    # ------------------------------------------------------------------ the loop
    async def _read(self, name: str, ctrl) -> Optional[Any]:
        try:
            ev = await asyncio.wait_for(ctrl.get_events(), EVENT_TIMEOUT_S)
        except Exception as e:                      # timeout, unplugged, gRPC error: all mean "can't trust it"
            self._rate_limited_log(f"{name}: cannot read events ({type(e).__name__}: {e})")
            self.raw[name] = {}
            return None
        tup = _events_to_tuples(ev)
        self.raw[name] = tup
        return padhub.pad_from_events(tup, self.invert, self.trigger_signed, self.hat_up_is_negative)

    async def _loop(self) -> None:
        period = 1.0 / SEND_HZ
        while True:
            t0 = time.monotonic()
            try:
                names = list(self.sources)
                pads = dict(zip(names, await asyncio.gather(*(self._read(n, self.sources[n]) for n in names))))
                self.pads = pads
                cmds = [] if self.paused else self.hub.step(pads, t0)
                await self._send(cmds, t0)
            except asyncio.CancelledError:
                raise
            except Exception as e:                  # never let the loop die silently; fail safe instead
                self._rate_limited_log(f"teleop loop error: {type(e).__name__}: {e}")
                await self._safe_stop()
            await asyncio.sleep(max(0.0, period - (time.monotonic() - t0)))

    async def _send(self, cmds: List[Tuple[str, str]], now: float) -> None:
        for target, line in cmds:
            if target == "info":
                if line == "@status":
                    await self._log_status()
                else:
                    self.logger.info("teleop: %s", line)
                continue
            role, cmd = padhub.translate(target, line)
            if not self.dedup.should_send(cmd, now):
                continue
            res = self.arm if role == "arm" else self.dispenser
            tag = f"{role}: {cmd}"
            self.recent = (self.recent + [tag])[-10:]
            if self.dry_run:
                self.logger.info("teleop (dry run) -> %s", tag)
            elif res is None:
                self._rate_limited_log(f"no {role} resource configured, dropped {cmd}")
            else:
                reply = await res.do_command(cmd)
                if reply and not reply.get("ok", True):
                    self._rate_limited_log(f"{role} refused {cmd}: {reply.get('error')}")

    async def _log_status(self) -> None:
        for role, res in (("arm", self.arm), ("dispenser", self.dispenser)):
            if res is not None:
                s = await res.do_command({"command": "status"})
                self.logger.info("teleop status %s: %s", role, s.get("status", s))

    async def _safe_stop(self) -> None:
        self.dedup.reset()
        for res, cmd in ((self.arm, {"command": "stop"}), (self.dispenser, {"command": "close_all"})):
            if res is not None and not self.dry_run:
                try:
                    await res.do_command(cmd)
                except Exception:
                    pass

    def _rate_limited_log(self, msg: str) -> None:
        self.errors += 1
        if time.monotonic() - self._last_err_log > 5.0:
            self._last_err_log = time.monotonic()
            self.logger.warning("teleop: %s", msg)

    # ------------------------------------------------------------------ Viam API
    async def do_command(self, command: Mapping[str, ValueTypes], *, timeout: Optional[float] = None, **kwargs) -> Mapping[str, ValueTypes]:
        name = str(command.get("command", "")).lower()
        if name == "pad":
            return {"ok": True, "active": self.hub.active,
                    "sources": {n: {"raw": {c: list(v) for c, v in self.raw.get(n, {}).items()},
                                    "pad": (vars(p) if p is not None else None)} for n, p in self.pads.items()}}
        if name == "status":
            return {"ok": True, "active": self.hub.active, "dry_run": self.dry_run, "paused": self.paused,
                    "sources": list(self.sources), "recent_commands": list(self.recent), "errors": self.errors}
        if name == "set_dry_run":
            self.dry_run = bool(command.get("value"))
            return {"ok": True, "dry_run": self.dry_run}
        if name == "pause":
            self.paused = bool(command.get("value", True))
            if self.paused:
                await self._safe_stop()
            return {"ok": True, "paused": self.paused}
        return {"ok": False, "error": f"unknown command {name!r}"}

    async def get_status(self, *, timeout: Optional[float] = None, **kwargs) -> Mapping[str, ValueTypes]:
        return {"active": self.hub.active or "", "dry_run": self.dry_run, "paused": self.paused}

    async def get_geometries(self, *, extra: Optional[Dict[str, Any]] = None, timeout: Optional[float] = None) -> Sequence[Geometry]:
        return []

    async def stop(self, *, extra: Optional[Mapping[str, Any]] = None, timeout: Optional[float] = None, **kwargs) -> None:
        await self._safe_stop()

    async def close(self):
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass
            self._task = None
        await self._safe_stop()
