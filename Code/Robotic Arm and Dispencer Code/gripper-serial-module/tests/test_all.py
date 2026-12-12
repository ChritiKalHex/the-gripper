"""Run:  python3 -m unittest discover -s tests -v      (no hardware, no Viam server needed)"""
import asyncio
import os
import sys
import time
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)

from fake_esp import FakeEsp                      # noqa: E402
from models import dispatch, esp_link             # noqa: E402
from models.esp_link import EspLink, parse_stat   # noqa: E402


def wait_for(pred, timeout=4.0):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        time.sleep(0.02)
    return False


class ParseTests(unittest.TestCase):
    def test_parse_stat(self):
        s = parse_stat("STAT en=1 spd=0.50 pos=1.00,2.00 ang=34.2,nan,-nan ok=1,0 valves=0,1,0")
        self.assertEqual(s["en"], 1)
        self.assertEqual(s["spd"], 0.5)
        self.assertEqual(s["pos"], [1.0, 2.0])
        self.assertEqual(s["ang"], [34.2, None, None])        # NaN -> None so it survives serialisation
        self.assertEqual(s["ok"], [1, 0])
        self.assertEqual(s["valves"], [0, 1, 0])


class FakeLink:
    def __init__(self, stat=None, result=("OK", "")):
        self.stat, self.result, self.sent, self.jogs, self.connected = stat or {}, result, [], [], True
    def request(self, line, timeout=0.4): self.sent.append(line); return self.result
    def set_jog(self, axis, value): self.jogs.append((axis, value))
    def stop_all(self): self.sent.append("STOP"); return ("OK", "")
    def status(self): return {"connected": True, "stat": self.stat}


class DispatchTests(unittest.TestCase):
    def h(self, link, role, cmd, **kw): return dispatch.handle(link, role, cmd, **kw)

    def test_arm_commands_become_firmware_lines(self):
        l = FakeLink()
        self.h(l, "arm", {"command": "enable", "value": True})
        self.h(l, "arm", {"command": "move", "axis": "el", "value": 20})
        self.h(l, "arm", {"command": "speed", "value": 0.25})
        self.h(l, "arm", {"command": "claw", "deg": 45})
        self.h(l, "arm", {"command": "zero_reset"})
        self.assertEqual(l.sent, ["EN 1", "MOVE EL 20.000", "SPEED 0.25", "CLAW 45", "ZERO RESET"])

    def test_jog_goes_to_hold_logic_and_warns_when_disabled(self):
        l = FakeLink(stat={"en": 0})
        r = self.h(l, "arm", {"command": "jog", "axis": "SH", "value": 0.5})
        self.assertEqual(l.jogs, [("SH", 0.5)])
        self.assertTrue(r["ok"]); self.assertIn("warning", r)

    def test_bad_input_is_rejected_not_sent(self):
        l = FakeLink()
        for cmd in ({"command": "jog", "axis": "XX", "value": 1}, {"command": "jog", "axis": "SH", "value": 5},
                    {"command": "speed", "value": 2}, {"command": "move", "axis": "SH"},
                    {"command": "jog", "axis": "SH", "value": float("nan")}, {"command": "claw", "deg": 400},
                    {"command": "fly"}):
            r = self.h(l, "arm", cmd)
            self.assertFalse(r["ok"], cmd)
        self.assertEqual(l.sent + l.jogs, [])

    def test_firmware_error_is_passed_back(self):
        r = self.h(FakeLink(result=("ERR", "disabled")), "arm", {"command": "move", "axis": "SH", "value": 1})
        self.assertEqual(r, {"ok": False, "error": "disabled"})

    def test_dispenser(self):
        l = FakeLink()
        self.h(l, "dispenser", {"command": "valve", "index": 2, "open": True})
        self.h(l, "dispenser", {"command": "valve", "drink": "Juice", "open": False}, drinks=["cola", "juice", "water"])
        self.h(l, "dispenser", {"command": "close_all"})
        self.assertEqual(l.sent, ["VALVE 2 1", "VALVE 1 0", "CLOSEALL"])
        self.assertFalse(self.h(l, "dispenser", {"command": "valve", "index": 3, "open": True})["ok"])
        self.assertFalse(self.h(l, "dispenser", {"command": "valve", "drink": "beer", "open": True}, drinks=["cola"])["ok"])
        self.assertFalse(self.h(l, "dispenser", {"command": "jog", "axis": "SH", "value": 1})["ok"])   # arm cmd on dispenser

    def test_raw_is_gated(self):
        l = FakeLink()
        self.assertFalse(self.h(l, "arm", {"command": "raw", "line": "STAT"})["ok"])
        self.assertTrue(self.h(l, "arm", {"command": "raw", "line": "STAT"}, allow_raw=True)["ok"])


class LinkTests(unittest.TestCase):
    def setUp(self):
        self.fakes, self.links = [], []

    def tearDown(self):
        for l in self.links: l.shutdown()
        for f in self.fakes: f.close()

    def make(self, role="arm", fake_role=None, **kw):
        f = FakeEsp(fake_role or role); self.fakes.append(f)
        l = EspLink(role, port=f.path, **kw); self.links.append(l); l.start()
        return f, l

    def test_connects_identifies_and_reads_telemetry(self):
        f, l = self.make()
        self.assertTrue(wait_for(lambda: l.connected and l.stat.get("pot")))
        self.assertEqual(l.stat["pot"], [1650, 1648])
        self.assertEqual(l.stat["ang"], [34.2, -3.0, None])
        self.assertEqual(l.status()["port"], f.path)

    def test_wrong_board_is_refused_with_a_useful_error(self):
        f, l = self.make(role="arm", fake_role="dispenser")
        self.assertTrue(wait_for(lambda: "expected 'arm'" in l.last_error))
        self.assertFalse(l.connected)

    def test_request_returns_firmware_ok_and_err(self):
        f, l = self.make()
        self.assertTrue(wait_for(lambda: l.connected))
        self.assertEqual(l.request("MOVE SH 5"), ("ERR", "disabled"))
        self.assertEqual(l.request("EN 1"), ("OK", ""))
        self.assertEqual(l.request("MOVE SH 5"), ("OK", ""))

    def test_request_when_disconnected(self):
        l = EspLink("arm", port="/dev/does-not-exist"); self.links.append(l)
        self.assertEqual(l.request("STOP")[0], "DISCONNECTED")

    def test_held_jog_is_refreshed_then_stopped_when_client_goes_quiet(self):
        f, l = self.make()
        self.assertTrue(wait_for(lambda: l.connected))
        old = esp_link.JOG_HOLD_S; esp_link.JOG_HOLD_S = 0.5
        try:
            l.set_jog("SH", 0.5)
            self.assertTrue(wait_for(lambda: len(f.received("JOG SH 0.50")) >= 4, 2.0), "jog not being refreshed")
            self.assertTrue(wait_for(lambda: f.received("JOG SH 0") and f.received("JOG SH 0")[-1] == "JOG SH 0", 3.0),
                            "jog never stopped after the client went quiet")
            n = len(f.received("JOG SH 0.50")); time.sleep(0.4)
            self.assertEqual(len(f.received("JOG SH 0.50")), n, "still jogging after timeout")
        finally:
            esp_link.JOG_HOLD_S = old

    def test_explicit_zero_and_stop_clear_jogs(self):
        f, l = self.make()
        self.assertTrue(wait_for(lambda: l.connected))
        l.set_jog("EL", -0.4); time.sleep(0.25)
        l.set_jog("EL", 0); time.sleep(0.05); n = len(f.received("JOG EL -0.40")); time.sleep(0.3)
        self.assertEqual(len(f.received("JOG EL -0.40")), n)
        l.set_jog("BASE", 1.0); self.assertEqual(l.stop_all(), ("OK", "")); time.sleep(0.05)
        n = len(f.received("JOG BASE 1.00")); time.sleep(0.3)
        self.assertEqual(len(f.received("JOG BASE 1.00")), n)
        self.assertIn("STOP", f.received())

    def test_dispenser_is_pinged_continuously(self):
        f, l = self.make(role="dispenser")
        self.assertTrue(wait_for(lambda: l.connected))
        self.assertTrue(wait_for(lambda: len(f.received("PING")) >= 3, 2.0))

    def test_shutdown_puts_hardware_in_safe_state(self):
        f, l = self.make()
        self.assertTrue(wait_for(lambda: l.connected))
        l.set_jog("SH", 0.5); l.shutdown()
        self.assertTrue(wait_for(lambda: "STOP" in f.received(), 1.0))
        d, dl = self.make(role="dispenser"); self.assertTrue(wait_for(lambda: dl.connected))
        dl.shutdown(); self.assertTrue(wait_for(lambda: "CLOSEALL" in d.received(), 1.0))


class ModelTests(unittest.TestCase):
    """Exercises the real Viam SDK class: config validation, new(), do_command, stop(), close()."""
    def cfg(self, **attrs):
        from viam.proto.app.robot import ComponentConfig
        c = ComponentConfig(name="arm-esp", api="rdk:component:generic",
                            model="the-grippers:gripper-serial-module:serial-bridge")
        c.attributes.update(attrs)
        return c

    def test_validate_config(self):
        from models.serial_bridge import SerialBridge as M
        self.assertEqual(M.validate_config(self.cfg(role="arm")), ([], []))
        for bad in ({}, {"role": "claw"}, {"role": "arm", "port": 5}, {"role": "dispenser", "drinks": "cola"}):
            with self.assertRaises(Exception): M.validate_config(self.cfg(**bad))

    def test_end_to_end_through_the_sdk_class(self):
        from models.serial_bridge import SerialBridge as M
        fake = FakeEsp("arm")
        async def run():
            res = M.new(self.cfg(role="arm", port=fake.path), {})
            try:
                self.assertTrue(await asyncio.to_thread(wait_for, lambda: res.link.connected))
                r = await res.do_command({"command": "move", "axis": "SH", "value": 5.0})
                self.assertEqual(r, {"ok": False, "error": "disabled"})
                self.assertEqual(await res.do_command({"command": "enable", "value": True}), {"ok": True})
                self.assertEqual(await res.do_command({"command": "move", "axis": "SH", "value": 5.0}), {"ok": True})
                await asyncio.to_thread(wait_for, lambda: res.link.stat.get("en") == 1)
                st = await res.do_command({"command": "status"})
                self.assertTrue(st["status"]["connected"]); self.assertEqual(st["status"]["stat"]["pot"], [1650, 1648])
                await res.stop()
                gs = await res.get_status()
                self.assertTrue(gs["connected"]); self.assertEqual(gs["role"], "arm"); self.assertEqual(gs["stat"]["pot"], [1650, 1648])
                self.assertEqual(await res.get_geometries(), [])
            finally:
                await res.close()
            self.assertEqual((await res.do_command({"command": "status"}))["ok"], False)   # closed
            self.assertFalse((await res.get_status())["connected"])
        asyncio.run(run())
        self.assertIn("STOP", fake.received()); fake.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
