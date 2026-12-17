"""Start toggle + D-pad claw. No hardware:  python3 -m unittest discover -s tests -v"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from models import dispatch, padhub                  # noqa: E402
from models.mapper import Mapper, Pad                # noqa: E402


class FakeLink:
    """Behaves like the arm ESP for EN and CLAW."""

    def __init__(self, en=0, claw=90, age=0.02):
        self.connected, self.age, self.sent = True, age, []
        self.stat = {"en": en, "claw": claw}

    def status(self):
        return {"stat_age_s": self.age, "stat": dict(self.stat)}

    def request(self, line):
        self.sent.append(line)
        verb, value = line.split()
        self.stat["en" if verb == "EN" else "claw"] = int(value)
        return "OK", ""


def run(link, hub, pads, now):
    for target, line in hub.step({"gamepad": pads}, now):
        t = padhub.translate(target, line)
        if t and t[0] == "arm" and t[1]["command"] in ("toggle_enable", "claw_step"):
            assert dispatch.handle(link, "arm", t[1])["ok"]


def hub():
    h = padhub.PadHub(Mapper())
    h.step({"gamepad": Pad()}, 0.0)        # first look is only remembered
    return h


class Controls(unittest.TestCase):
    def test_start_toggles_each_press_not_while_held(self):
        link, h = FakeLink(), hub()
        for i, pad in enumerate([Pad(start=True), Pad(start=True), Pad(), Pad(start=True), Pad()]):
            run(link, h, pad, 0.1 * (i + 1))
        self.assertEqual(link.sent, ["EN 1", "EN 0"])

    def test_toggle_follows_the_esp_not_a_local_flag(self):
        link = FakeLink(en=1)                # e.g. enabled from the dashboard
        dispatch.handle(link, "arm", {"command": "toggle_enable"})
        self.assertEqual(link.sent, ["EN 0"])

    def test_stale_telemetry_disables(self):
        link = FakeLink(en=0, age=5.0)
        dispatch.handle(link, "arm", {"command": "toggle_enable"})
        self.assertEqual(link.sent, ["EN 0"])

    def _hold(self, pad, start=90, seconds=1.0):
        link, h = FakeLink(claw=start), hub()
        for i in range(int(seconds * 25) + 1):
            run(link, h, pad, 1.0 + i / 25)
        return link

    def test_dpad_moves_claw_both_ways_at_the_set_rate(self):
        self.assertAlmostEqual(self._hold(Pad(right=True)).stat["claw"], 152, delta=2)
        self.assertAlmostEqual(self._hold(Pad(left=True)).stat["claw"], 28, delta=2)

    def test_claw_clamps(self):
        self.assertEqual(self._hold(Pad(right=True), start=170).stat["claw"], 180)
        self.assertEqual(self._hold(Pad(left=True), start=10).stat["claw"], 0)

    def test_release_stops(self):
        link, h = FakeLink(), hub()
        run(link, h, Pad(right=True), 1.0)
        for i in range(5):
            run(link, h, Pad(), 1.1 + i)
        self.assertEqual(link.sent, ["CLAW 92"])

    def test_b_latches_claw_until_released(self):
        link, h = FakeLink(), hub()
        run(link, h, Pad(right=True), 1.0)
        run(link, h, Pad(right=True, b=True), 1.04)
        run(link, h, Pad(right=True), 1.08)
        self.assertEqual(link.sent, ["CLAW 92"])
        run(link, h, Pad(), 1.12)
        run(link, h, Pad(right=True), 1.16)
        self.assertEqual(link.sent, ["CLAW 92", "CLAW 94"])

    def test_viam_hat_events_reach_the_claw(self):
        p = padhub.pad_from_events({"AbsoluteHat0X": ("PositionChangeAbs", -1.0)})
        self.assertTrue(p.left and not p.right)


if __name__ == "__main__":
    unittest.main()
