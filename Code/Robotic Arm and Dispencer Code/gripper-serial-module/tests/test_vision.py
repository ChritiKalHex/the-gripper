"""Run:  python3 -m unittest discover -s tests -v      (no hardware or camera needed)"""

import asyncio
import logging
import math
import os
import sys
import threading
import time
import unittest

import cv2
import numpy as np

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)

from fake_esp import FakeEsp  # noqa: E402

from models import dispatch, vision  # noqa: E402
from models.esp_link import EspLink  # noqa: E402
from models.planner import MEASURE, Planner  # noqa: E402
from models.tagpose import C310_DIST, C310_K, TagFinder  # noqa: E402

SETUP = {
    "camera_to_claw_mm": {"right": 5, "down": 40, "forward": 90},
    "tip_to_claw_mm": 120,
    "p": [0, 250],
    "b": [50, 99],
    "y0": [251, 330],
    "x0": [498, 388],
    "m2": [187, 450],
    "z_end": [520, 480],
    "tip": [640, 250],
    "reference_pos": {"SH": 3, "EL": -4},
    "base_sign": 1,
    "pitch_sign": 1,
}


def picture(rvec, tvec, tag=3, size=23.8):
    """A camera picture of a tag at a known pose, lens distortion included."""
    px_per_tag, quiet = 400, 100
    family = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
    art = np.full((px_per_tag + 2 * quiet,) * 2, 255, np.uint8)
    art[quiet:-quiet, quiet:-quiet] = cv2.aruco.generateImageMarker(family, tag, px_per_tag)
    k, dist = np.array(C310_K), np.array(C310_DIST)
    v, u = np.mgrid[0:720, 0:1280].astype(np.float64)
    rays = cv2.undistortPoints(np.stack([u.ravel(), v.ravel()], 1).reshape(-1, 1, 2), k, dist).reshape(-1, 2)
    r, _ = cv2.Rodrigues(np.array(rvec, float))
    d = np.c_[rays, np.ones(len(rays))]
    s = (r[:, 2] @ np.array(tvec, float)) / (d @ r[:, 2])
    on_tag = (d * s[:, None] - np.array(tvec, float)) @ r  # tag frame; art is upside down in it
    art_px = (-on_tag[:, :2] / size * px_per_tag + px_per_tag / 2 + quiet - 0.5).astype(np.float32)
    m = art_px.reshape(720, 1280, 2)
    img = cv2.remap(art, m[..., 0], m[..., 1], cv2.INTER_LINEAR, borderValue=255)
    return cv2.cvtColor(cv2.GaussianBlur(img, (3, 3), 0), cv2.COLOR_GRAY2BGR)


class TagTests(unittest.TestCase):
    def test_known_poses(self):
        finder = TagFinder(23.8)
        for rvec, tvec in [
            ((0, 0, math.pi), (0, 0, 200)),
            ((0.2, 0.1, 3.0), (40, -25, 250)),
            ((0, 0.3, 2.5), (-70, 30, 300)),
        ]:
            got = finder.find(picture(rvec, tvec))
            self.assertEqual(list(got), [3])
            self.assertLess(np.linalg.norm(got[3]["tvec"] - tvec), 0.015 * tvec[2])

    def test_nothing_in_view(self):
        self.assertEqual(TagFinder(23.8).find(np.full((720, 1280, 3), 200, np.uint8)), {})


class PlannerTests(unittest.TestCase):
    def test_refuses_until_everything_is_measured(self):
        self.assertEqual(Planner({}).missing, list(MEASURE))
        for name in MEASURE:
            p = Planner({k: v for k, v in SETUP.items() if k != name})
            with self.assertRaisesRegex(ValueError, name):
                p.plan([0, 0, 200], [0] * 5)

    def test_malformed_attributes(self):
        for bad in ({"m2": [1]}, {"m2": ["a", 2]}, {"base_sign": 2}, {"limits": {"SH": 5}}, {"standoff_mm": -1}):
            with self.assertRaises(ValueError):
                Planner(bad)

    def test_claw_ends_up_level_and_short_of_the_tag(self):
        rng, solved = np.random.default_rng(1), 0
        for _ in range(60):
            signs = {"base_sign": int(rng.choice([-1, 1])), "pitch_sign": int(rng.choice([-1, 1]))}
            p = Planner({**SETUP, **signs})
            pos = [*rng.uniform(-20, 40, 2), rng.uniform(-40, 40), 5.0, 0.0]
            tvec = rng.uniform([-60, -40, 150], [60, 40, 260])

            def claw(q):
                s = p.arm.solve(q[0] - 3, q[1] + 4)
                a = math.radians(signs["base_sign"] * q[2])
                r = s["tip"][0] + 120
                level = math.degrees(s["theta2"]) + signs["pitch_sign"] * q[3]
                return np.array([r * math.cos(a), r * math.sin(a), s["tip"][1]]), a, level

            c0, a0, level0 = claw(pos)
            right, down, fwd = np.array(tvec) - (5, 40, 90)
            tag = c0 + [fwd * math.cos(a0) - right * math.sin(a0), fwd * math.sin(a0) + right * math.cos(a0), -down]
            try:
                m = p.plan(tvec, pos)
            except ValueError:
                continue
            solved += 1
            c1, _, level1 = claw([m["SH"], m["EL"], m["BASE"], m["PITCH"]])
            self.assertAlmostEqual(np.linalg.norm(tag - c1), 50, delta=1)
            self.assertAlmostEqual(tag[2], c1[2], delta=1)
            self.assertAlmostEqual(level0, level1, delta=0.1)
            self.assertTrue(-100 <= m["SH"] <= 100 and -100 <= m["EL"] <= 100 and -45 <= m["PITCH"] <= 45)
        self.assertGreater(solved, 10)

    def test_out_of_reach(self):
        with self.assertRaisesRegex(ValueError, "out of reach"):
            Planner(SETUP).plan([0, 0, 3000], [0] * 5)


class MoveAllTests(unittest.TestCase):
    def setUp(self):
        self.esp = FakeEsp("arm", enabled_start=True)
        self.link = EspLink("arm", self.esp.path)
        self.link.start()
        end = time.time() + 8
        while not (self.link.connected and self.link.stat) and time.time() < end:
            time.sleep(0.02)

    def tearDown(self):
        self.link.shutdown()
        self.esp.close()

    def test_sends_every_axis(self):
        r = dispatch.handle(self.link, "arm", {"command": "move_all", "targets": {"SH": 5, "BASE": -2}})
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.esp.received("MOVE"), ["MOVE SH 5.000", "MOVE BASE -2.000"])

    def test_bad_targets_send_nothing(self):
        for t in (None, {}, {"SH": "x"}, {"NOPE": 1, "SH": 2}):
            self.assertFalse(dispatch.handle(self.link, "arm", {"command": "move_all", "targets": t})["ok"])
        self.assertEqual(self.esp.received("MOVE"), [])

    def test_failure_stops_the_rest(self):
        self.esp.enabled = False
        r = dispatch.handle(self.link, "arm", {"command": "move_all", "targets": {"SH": 5, "EL": 2}})
        self.assertFalse(r["ok"])
        self.assertEqual(self.esp.received("MOVE"), ["MOVE SH 5.000"])
        self.assertEqual(self.esp.received("STOP"), ["STOP"])

    def test_stop_partway_wins(self):
        reply = self.esp._reply

        def slow(line):
            if line.startswith("MOVE"):
                time.sleep(0.15)
            reply(line)

        self.esp._reply = slow
        out = []
        t = threading.Thread(target=lambda: out.append(self.link.move_all({"SH": 1, "EL": 2, "BASE": 3, "PITCH": 4})))
        t.start()
        time.sleep(0.2)
        self.assertEqual(self.link.stop_all()[0], "OK")
        t.join()
        self.assertEqual(out, [("ERR", "stopped")])
        sent = [x for x in self.esp.received() if x.startswith(("MOVE", "STOP"))]
        self.assertEqual(sent[-1], "STOP")
        self.assertLess(len(sent), 5)


class FakeArm:
    def __init__(self):
        self.pos, self.en, self.sent = [0.0, 0.0, 0.0, 0.0, 0.0], 1, []
        self.zero = 0.0  # wrist pitch zero, degrees from home

    async def do_command(self, cmd):
        if cmd["command"] == "status":
            stat = {"pos": list(self.pos), "en": self.en}
            return {"ok": True, "status": {"connected": True, "stat_age_s": 0.05, "stat": stat}}
        if cmd["command"] == "zero_reset":
            self.pos[3] += self.zero  # telemetry goes back to counting from home
            self.zero = 0.0
            return {"ok": True}
        self.sent.append(cmd)
        return {"ok": True}


class VisionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.v = vision.AprilTagVision("vision")
        self.v.arm, self.v.planner = FakeArm(), Planner(SETUP)
        self.v._plan, self.v._plan_count, self.v._busy = None, 0, asyncio.Lock()
        self.v.camera = cam = vision.Camera(None, TagFinder(23.8), logging.getLogger("test"))
        self.frame = picture((0, 0, math.pi), (10, 20, 220))
        self.feeding = True

        async def feed():
            while self.feeding:
                cam.process(self.frame, time.monotonic())
                await asyncio.sleep(0.05)

        self.task = asyncio.create_task(feed())
        await asyncio.sleep(0.1)

    async def asyncTearDown(self):
        self.feeding = False
        await self.task

    async def cmd(self, name, **kw):
        return await self.v.do_command({"command": name, **kw})

    async def test_status_and_frame(self):
        s = (await self.cmd("status"))["status"]
        self.assertEqual([t["id"] for t in s["tags"]], [3])
        self.assertAlmostEqual(s["tags"][0]["claw"][2], 130, delta=4)
        self.assertTrue((await self.cmd("frame"))["jpeg"].startswith("/9j/"))

    async def test_plan_then_go_once(self):
        p = await self.cmd("plan")
        self.assertTrue(p["ok"], p)
        self.assertEqual(self.v.arm.sent, [])  # planning never moves
        g = await self.cmd("go", plan_id=float(p["plan_id"]))  # Viam turns every number into a float
        self.assertTrue(g["ok"], g)
        self.assertEqual(self.v.arm.sent, [{"command": "move_all", "targets": p["move"]}])
        self.assertFalse((await self.cmd("go", plan_id=p["plan_id"]))["ok"])
        self.assertEqual(len(self.v.arm.sent), 1)

    async def test_moved_wrist_zero_does_not_change_the_plan(self):
        self.v.arm.pos[3] = 12.0
        want = (await self.cmd("plan"))["move"]["PITCH"]
        self.v.arm.pos[3], self.v.arm.zero = 2.0, 10.0  # same pose, but someone pressed "set wrist zero"
        self.assertAlmostEqual((await self.cmd("plan"))["move"]["PITCH"], want, delta=0.3)

    async def test_go_refuses_if_anything_changed(self):
        for change in (
            lambda: self.v.arm.pos.__setitem__(0, 2.0),
            lambda: setattr(self.v.arm, "en", 0),
            lambda: self.v._plan.__setitem__("time", time.monotonic() - 60),
            lambda: setattr(self.v, "_plan", None),
        ):
            self.v.arm.pos, self.v.arm.en = [0.0] * 5, 1
            p = await self.cmd("plan", tag=3)
            self.assertTrue(p["ok"], p)
            change()
            self.assertFalse((await self.cmd("go", plan_id=p["plan_id"]))["ok"])
        self.assertEqual(self.v.arm.sent, [])

    async def test_plan_refusals(self):
        self.assertIn("not in view", (await self.cmd("plan", tag=9))["error"])
        self.v.planner = Planner({})
        self.assertIn("missing", (await self.cmd("plan"))["error"])


if __name__ == "__main__":
    unittest.main()
