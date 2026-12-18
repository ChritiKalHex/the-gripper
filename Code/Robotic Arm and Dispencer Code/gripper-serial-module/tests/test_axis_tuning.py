"""Per-motor speed trim and acceleration commands. No hardware:  python3 -m unittest discover -s tests -v"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from models import dispatch                          # noqa: E402
from models.esp_link import parse_stat               # noqa: E402


class FakeLink:
    """Records what would go down the serial cable and answers with a canned reply."""

    connected = True

    def __init__(self, reply=("OK", "")):
        self.sent, self.reply = [], reply

    def request(self, line):
        self.sent.append(line)
        return self.reply


def arm(link, **cmd):
    return dispatch.handle(link, "arm", cmd)


class AxisTuning(unittest.TestCase):
    def test_speed_without_axis_is_still_the_master_scale(self):
        link = FakeLink()
        self.assertTrue(arm(link, command="speed", value=0.5)["ok"])
        self.assertEqual(link.sent, ["SPEED 0.50"])

    def test_speed_with_axis_is_that_motors_trim(self):
        link = FakeLink()
        self.assertTrue(arm(link, command="speed", axis="el", value=0.4)["ok"])
        self.assertTrue(arm(link, command="speed", axis="Pitch", value=1)["ok"])
        self.assertTrue(arm(link, command="speed", axis="shoulder", value=0)["ok"])
        self.assertEqual(link.sent, ["SPEED EL 0.40", "SPEED PITCH 1.00", "SPEED SH 0.00"])

    def test_bad_speed_is_rejected_before_the_cable(self):
        link = FakeLink()
        for cmd in ({"value": 1.5}, {"value": -0.1}, {"value": "fast"}, {"axis": "EL"},
                    {"axis": "NOPE", "value": 0.5}, {"axis": "EL", "value": float("nan")}):
            out = arm(link, command="speed", **cmd)
            self.assertFalse(out["ok"], cmd)
        self.assertEqual(link.sent, [])

    def test_accel_sends_axis_and_scale(self):
        link = FakeLink()
        self.assertTrue(arm(link, command="accel", axis="BASE", value=0.25)["ok"])
        self.assertTrue(arm(link, command="accel", axis="roll", value=1)["ok"])
        self.assertEqual(link.sent, ["ACCEL BASE 0.25", "ACCEL ROLL 1.00"])

    def test_bad_accel_is_rejected_before_the_cable(self):
        link = FakeLink()
        for cmd in ({"axis": "EL"}, {"value": 0.5}, {"axis": "EL", "value": 0.0},
                    {"axis": "EL", "value": 0.01}, {"axis": "EL", "value": 2},
                    {"axis": "NOPE", "value": 0.5}):
            out = arm(link, command="accel", **cmd)
            self.assertFalse(out["ok"], cmd)
        self.assertEqual(link.sent, [])

    def test_esp_refusal_reaches_the_dashboard(self):
        link = FakeLink(reply=("ERR", "axis moving"))
        self.assertEqual(arm(link, command="accel", axis="EL", value=0.5), {"ok": False, "error": "axis moving"})

    def test_stat_reports_per_axis_values_as_lists(self):
        stat = parse_stat("STAT en=1 spd=0.50 aspd=1.00,0.40,1.00,1.00,1.00 acc=1.00,0.50,1.00,0.25,1.00")
        self.assertEqual(stat["aspd"], [1.0, 0.4, 1.0, 1.0, 1.0])
        self.assertEqual(stat["acc"], [1.0, 0.5, 1.0, 0.25, 1.0])
        self.assertEqual(stat["spd"], 0.5)


if __name__ == "__main__":
    unittest.main()