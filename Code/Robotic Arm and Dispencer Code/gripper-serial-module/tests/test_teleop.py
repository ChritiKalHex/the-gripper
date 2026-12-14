"""Controller + pot-sync tests. Run all:  python3 -m unittest discover -s tests -v"""
import asyncio
import os
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)

from models import dispatch, padhub                     # noqa: E402
from models.mapper import Mapper, Pad                   # noqa: E402
from models.potcal import PotCalibration                # noqa: E402


def ev(**controls):
    """ev(AbsoluteRZ=1.0, ButtonEast=1) -> the tuple form pad_from_events takes."""
    return {k: ("PositionChangeAbs" if k.startswith("Absolute") else "ButtonPress", float(v)) for k, v in controls.items()}


class PadFromEventsTests(unittest.TestCase):
    def test_xbox_layout(self):
        p = padhub.pad_from_events(ev(AbsoluteX=0.5, AbsoluteY=-1.0, AbsoluteRX=0.25, AbsoluteZ=0.7, AbsoluteRZ=1.0,
                                      ButtonSouth=1, ButtonEast=1, ButtonLT=1, ButtonMenu=1, ButtonSelect=1,
                                      AbsoluteHat0Y=-1.0, AbsoluteHat0X=1.0))
        self.assertEqual((p.lx, p.ly, p.rx), (0.5, -1.0, 0.25))
        self.assertEqual((p.lt, p.rt), (0.7, 1.0))
        self.assertTrue(p.a and p.b and p.lb and p.guide and p.back)
        self.assertTrue(p.up and p.right and not p.down and not p.left)
        self.assertFalse(p.x or p.y or p.rb or p.start)

    def test_disconnect_means_none(self):
        e = ev(AbsoluteRZ=1.0); e["ButtonSouth"] = ("Disconnect", 0.0)
        self.assertIsNone(padhub.pad_from_events(e))

    def test_resting_signed_trigger_cannot_run_the_arm(self):
        p = padhub.pad_from_events(ev(AbsoluteZ=-1.0, AbsoluteRZ=-1.0))       # a driver that reports rest as -1
        self.assertEqual((p.lt, p.rt), (0.0, 0.0))
        p = padhub.pad_from_events(ev(AbsoluteZ=-1.0, AbsoluteRZ=1.0), trigger_signed=True)
        self.assertEqual((p.lt, p.rt), (0.0, 1.0))

    def test_invert_and_hat(self):
        p = padhub.pad_from_events(ev(AbsoluteY=1.0), invert=["ly"])
        self.assertEqual(p.ly, -1.0)
        p = padhub.pad_from_events(ev(AbsoluteHat0Y=1.0), hat_up_is_negative=False)
        self.assertTrue(p.up)


class HubTests(unittest.TestCase):
    def pad(self, **kw): return Pad(**kw)

    def run_hub(self, hub, frames):
        """frames: list of {source: Pad|None}; returns the output of the last frame."""
        out, t = [], 0.0
        for f in frames:
            t += 0.04
            out = hub.step(f, t)
        return out

    def test_nothing_happens_until_someone_touches_something(self):
        hub = PadHub = padhub.PadHub()
        out = self.run_hub(hub, [{"gamepad": Pad(), "web": Pad()}] * 3)
        self.assertEqual(out, []); self.assertIsNone(hub.active)

    def test_trigger_jogs_the_elbow(self):
        hub = padhub.PadHub()
        out = self.run_hub(hub, [{"gamepad": Pad()}, {"gamepad": Pad(rt=1.0)}])
        self.assertIn(("arm", "JOG EL 1.00"), out); self.assertEqual(hub.active, "gamepad")

    def test_last_input_wins_and_b_from_the_other_source_is_not_swallowed(self):
        hub = padhub.PadHub()
        self.run_hub(hub, [{"gamepad": Pad(), "web": Pad()}, {"gamepad": Pad(lt=1.0), "web": Pad()}])
        self.assertEqual(hub.active, "gamepad")
        out = self.run_hub(hub, [{"gamepad": Pad(lt=1.0), "web": Pad(b=True)}])
        self.assertEqual(hub.active, "web")
        self.assertIn(("arm", "STOP"), out); self.assertIn(("dispenser", "CLOSEALL"), out)
        self.assertNotIn(("arm", "JOG SH 1.00"), out)                    # the old source's held trigger is ignored

    def test_stick_drift_inside_deadzone_does_not_steal_control(self):
        hub = padhub.PadHub()
        self.run_hub(hub, [{"a": Pad(), "b": Pad()}, {"a": Pad(rt=0.8), "b": Pad()}])
        self.run_hub(hub, [{"a": Pad(rt=0.8), "b": Pad(lx=0.05)}, {"a": Pad(rt=0.8), "b": Pad(lx=-0.07)}])
        self.assertEqual(hub.active, "a")

    def test_switching_source_does_not_turn_a_held_button_into_a_press(self):
        hub = padhub.PadHub()
        # web has A held from before we ever looked; gamepad is active; then the web user nudges a stick
        self.run_hub(hub, [{"gamepad": Pad(), "web": Pad(a=True)}, {"gamepad": Pad(rt=0.5), "web": Pad(a=True)}])
        out = self.run_hub(hub, [{"gamepad": Pad(rt=0.5), "web": Pad(a=True, rx=1.0)}])
        self.assertEqual(hub.active, "web")
        self.assertNotIn(("arm", "HOME"), out)
        self.assertIn(("arm", "JOG BASE 1.00"), out)

    def test_losing_the_active_controller_stops_everything_once(self):
        hub = padhub.PadHub()
        self.run_hub(hub, [{"gamepad": Pad()}, {"gamepad": Pad(rt=1.0)}])
        out = self.run_hub(hub, [{"gamepad": None}])
        self.assertEqual(out.count(("arm", "STOP")), 1); self.assertIn(("dispenser", "CLOSEALL"), out)
        self.assertEqual(self.run_hub(hub, [{"gamepad": None}]), [])
        self.assertIsNone(hub.active)

    def test_reconnect_with_stick_held_is_ignored_until_it_changes(self):
        hub = padhub.PadHub()
        self.run_hub(hub, [{"g": Pad()}, {"g": Pad(rt=1.0)}, {"g": None}])
        out = self.run_hub(hub, [{"g": Pad(rt=1.0)}])                    # plugged back in, trigger already down
        self.assertEqual(out, [])


class TranslateTests(unittest.TestCase):
    def test_every_mapper_output_translates(self):
        m = Mapper(); seen = set()
        frames = [Pad(), Pad(lt=1, ly=-1, lx=1, rx=1, rt=1), Pad(start=True, a=True, y=True, up=True, down=True, x=True, guide=True, back=True),
                  Pad(), Pad(y=True), Pad(), Pad(b=True)]
        lines = m.startup() + m.lost() + [c for i, f in enumerate(frames) for c in m.update(f, i * 0.04)] + m.lost()
        for target, line in lines:
            r = padhub.translate(target, line)
            if target != "info":
                self.assertIsNotNone(r, line); seen.add(r[1]["command"])
        self.assertTrue({"jog", "enable", "speed", "stop", "home", "zero", "zero_reset", "close_all", "valve"} <= seen, seen)

    def test_specific_translations(self):
        self.assertEqual(padhub.translate("arm", "JOG PITCH -0.35"), ("arm", {"command": "jog", "axis": "PITCH", "value": -0.35}))
        self.assertEqual(padhub.translate("arm", "ZERO RESET"), ("arm", {"command": "zero_reset"}))
        self.assertEqual(padhub.translate("dispenser", "VALVE 2 1"), ("dispenser", {"command": "valve", "index": 2, "open": True}))
        self.assertIsNone(padhub.translate("info", "speed 60%"))

    def test_jog_dedup_sends_changes_and_keepalives_only(self):
        d = padhub.JogDedup(keepalive_s=0.4); j = lambda v: {"command": "jog", "axis": "SH", "value": v}
        self.assertTrue(d.should_send(j(0.5), 0.0))
        self.assertFalse(d.should_send(j(0.5), 0.1))
        self.assertTrue(d.should_send(j(0.6), 0.2))
        self.assertTrue(d.should_send(j(0.6), 0.7))                       # keepalive
        self.assertTrue(d.should_send({"command": "stop"}, 0.8))
        self.assertTrue(d.should_send(j(0.6), 0.81))                      # memory cleared by stop


class PotCalTests(unittest.TestCase):
    def cal(self):
        c = PotCalibration(None)
        # pot: 0.1 deg/mV, 500 mV = 0 deg; actuator: 50 mm at 0 deg, 150 mm at 90 deg (linear stand-in)
        c.add("SH", 500, 0, 50); c.add("SH", 1400, 90, 150)
        return c

    def test_fit_and_interpolation(self):
        c = self.cal()
        self.assertAlmostEqual(c.deg_from_mv("SH", 950), 45, places=3)
        self.assertAlmostEqual(c.mm_from_deg("SH", 45), 100, places=3)
        self.assertIsNone(c.mm_from_deg("SH", 140))                       # refuses to extrapolate
        self.assertIsNone(c.deg_from_mv("EL", 900))                       # uncalibrated
        self.assertLess(c.fit_error_deg("SH"), 1e-6)

    def test_degenerate_fit_is_refused(self):
        c = PotCalibration(None); c.add("SH", 800, 10); c.add("SH", 800, 50)
        self.assertIsNone(c.fit("SH"))

    def test_persistence_and_snippet(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "cal.json")
            c = PotCalibration(path); c.add("SH", 500, 0, 50); c.add("SH", 1400, 90, 150)
            c2 = PotCalibration(path)
            self.assertEqual(len(c2.points["SH"]), 2)
            snip = c2.snippet()
            self.assertIn("shoulderPotCal", snip); self.assertIn("need >= 2", snip)      # elbow not done yet
    def test_mm_from_mv_follows_the_poses(self):
    c = PotCalibration(None)
    for mv, deg, mm in ((1800, 60, 90), (1000, 0, 10), (1300, 30, 40)):  # unsorted on purpose
        c.add("EL", mv, deg, mm)
    self.assertAlmostEqual(c.mm_from_mv("EL", 1150), 25)
    self.assertAlmostEqual(c.mm_from_mv("EL", 1550), 65)
    self.assertIsNone(c.mm_from_mv("EL", 2500))   # too far outside the poses
    self.assertIsNone(c.mm_from_mv("SH", 1150))   # no poses yet


class PotLink:
    def __init__(self, mv=950.0, pos=80.0, ok=1):
        self.connected, self.sent = True, []
        self.stat = {"pot": [mv, 1200.0], "pos": [pos, 5.0], "ok": [ok, 1], "ang": [0.0, 0.0, 0.0]}
    def status(self): return {"connected": True, "stat": self.stat, "stat_age_s": 0.05}
    def request(self, line, timeout=0.4): self.sent.append(line); return ("OK", "")


class PotDispatchTests(unittest.TestCase):
    def h(self, link, cal, cmd): return dispatch.handle(link, "arm", cmd, cal=cal, sample_s=0.1)

    def test_capture_then_sync_corrects_drift(self):
        cal = PotCalibration(None)
        link = PotLink(mv=500)
        self.assertTrue(self.h(link, cal, {"command": "pot_capture", "joint": "SH", "deg": 0, "mm": 50})["ok"])
        link.stat["pot"][0] = 1400
        r = self.h(link, cal, {"command": "pot_capture", "joint": "SH", "deg": 90, "mm": 150})
        self.assertTrue(r["ok"]); self.assertEqual(r["points"], 2)
        link.stat["pot"][0] = 950; link.stat["pos"][0] = 80.0            # pot says 45 deg => 100 mm; open-loop says 80
        r = self.h(link, cal, {"command": "pot_sync", "joint": "SH", "max_delta_mm": 30})
        self.assertTrue(r["ok"], r); self.assertEqual(link.sent, ["SETPOS SH 100.000"])
        self.assertEqual(r["results"]["SH"]["delta_mm"], 20.0)

    def test_sync_refuses_big_correction_dry_run_and_bad_states(self):
        cal = PotCalibration(None); cal.add("SH", 500, 0, 50); cal.add("SH", 1400, 90, 150)
        link = PotLink(mv=950, pos=10.0)
        r = self.h(link, cal, {"command": "pot_sync", "joint": "SH"})                # 90 mm correction > 10 default
        self.assertFalse(r["ok"]); self.assertEqual(link.sent, [])
        r = self.h(link, cal, {"command": "pot_sync", "joint": "SH", "dry_run": True, "force": True})
        self.assertTrue(r["ok"]); self.assertEqual(link.sent, [])
        self.assertFalse(self.h(PotLink(ok=0), cal, {"command": "pot_sync", "joint": "SH"})["ok"])
        self.assertFalse(self.h(link, cal, {"command": "pot_sync", "joint": "EL"})["ok"])   # elbow uncalibrated

    def test_capture_rejects_a_moving_joint(self):
        cal = PotCalibration(None); link = PotLink(mv=500)
        import threading
        def wiggle():
            for v in (500, 560, 500, 570, 500, 580):
                link.stat["pot"][0] = v; time.sleep(0.03)
        threading.Thread(target=wiggle).start()
        r = dispatch.handle(link, "arm", {"command": "pot_capture", "joint": "SH", "deg": 0}, cal=cal, sample_s=0.2)
        self.assertFalse(r["ok"]); self.assertIn("still", r["error"])

    def test_status_reports_live_values(self):
        cal = PotCalibration(None); cal.add("SH", 500, 0, 50); cal.add("SH", 1400, 90, 150)
        r = self.h(PotLink(mv=950), cal, {"command": "pot_status"})
        self.assertAlmostEqual(r["live"]["SH"]["deg"], 45, places=2); self.assertTrue(r["calibration"]["SH"]["ready_for_sync"])


class FakeController:
    def __init__(self): self.state, self.fail = {}, False
    async def get_events(self, **kw):
        if self.fail: raise RuntimeError("controller gone")
        return {c: SimpleNamespace(event=("ButtonPress" if c.startswith("Button") else "PositionChangeAbs"), value=v, control=c)
                for c, v in self.state.items()}


class FakeResource:
    def __init__(self): self.calls = []
    async def do_command(self, cmd, **kw): self.calls.append(dict(cmd)); return {"ok": True}


class TeleopComponentTests(unittest.TestCase):
    def cfg(self, **extra):
        from viam.proto.app.robot import ComponentConfig
        c = ComponentConfig(name="teleop", api="rdk:component:generic", model="the-grippers:gripper-serial-module:teleop")
        c.attributes.update({"arm": "arm-esp", "dispenser": "dispenser-esp", "sources": ["gamepad", "webgamepad"], **extra})
        return c

    def test_validate_config(self):
        from models.teleop import Teleop as T
        req, opt = T.validate_config(self.cfg())
        self.assertEqual(list(req), ["arm-esp", "gamepad", "webgamepad"]); self.assertEqual(list(opt), ["dispenser-esp"])
        from viam.proto.app.robot import ComponentConfig
        bad = ComponentConfig(name="t"); bad.attributes.update({"arm": "arm-esp"})
        with self.assertRaises(Exception): T.validate_config(bad)

    def test_end_to_end(self):
        from models.teleop import Teleop as T
        from viam.components.generic import Generic
        from viam.components.input import Controller
        pad, web, arm, disp = FakeController(), FakeController(), FakeResource(), FakeResource()
        deps = {Controller.get_resource_name("gamepad"): pad, Controller.get_resource_name("webgamepad"): web,
                Generic.get_resource_name("arm-esp"): arm, Generic.get_resource_name("dispenser-esp"): disp}

        async def until(pred, t=3.0):
            end = time.monotonic() + t
            while time.monotonic() < end:
                if pred(): return True
                await asyncio.sleep(0.02)
            return False

        async def run():
            res = T.new(self.cfg(), deps)
            try:
                await asyncio.sleep(0.15)
                self.assertEqual(arm.calls, [])                                             # idle controllers: silence
                pad.state = {"AbsoluteRZ": 1.0}                                             # right trigger = elbow
                self.assertTrue(await until(lambda: {"command": "jog", "axis": "EL", "value": 1.0} in arm.calls))
                self.assertEqual((await res.do_command({"command": "status"}))["active"], "gamepad")
                n = len(arm.calls); await asyncio.sleep(0.3)
                self.assertLess(len(arm.calls) - n, 4)                                      # deduped: keepalive only, not 25 Hz
                web.state = {"ButtonEast": 1.0}                                             # B from the dashboard
                self.assertTrue(await until(lambda: {"command": "stop"} in arm.calls))
                self.assertTrue({"command": "close_all"} in disp.calls)
                self.assertEqual((await res.do_command({"command": "status"}))["active"], "webgamepad")
                pr = await res.do_command({"command": "pad"})
                self.assertTrue(pr["sources"]["webgamepad"]["pad"]["b"])
                # pull the USB controller mid-motion: it must stop
                web.state = {}; pad.state = {"AbsoluteRZ": 1.0}; await asyncio.sleep(0.2)
                pad.state = {"AbsoluteRZ": 0.9}
                await asyncio.sleep(0.15)
                arm.calls.clear(); pad.fail = True; web.fail = True
                self.assertTrue(await until(lambda: {"command": "stop"} in arm.calls))
            finally:
                await res.close()
        asyncio.run(run())

    def test_dry_run_sends_nothing(self):
        from models.teleop import Teleop as T
        from viam.components.generic import Generic
        from viam.components.input import Controller
        pad, arm = FakeController(), FakeResource()
        deps = {Controller.get_resource_name("gamepad"): pad, Controller.get_resource_name("webgamepad"): FakeController(),
                Generic.get_resource_name("arm-esp"): arm}
        async def run():
            res = T.new(self.cfg(dry_run=True), deps)
            try:
                await asyncio.sleep(0.1); pad.state = {"AbsoluteRZ": 1.0}; await asyncio.sleep(0.3)
                self.assertEqual(arm.calls, [])
                self.assertTrue(any("jog" in c for c in (await res.do_command({"command": "status"}))["recent_commands"]))
            finally:
                await res.close()
        asyncio.run(run())


if __name__ == "__main__":
    unittest.main(verbosity=2)
