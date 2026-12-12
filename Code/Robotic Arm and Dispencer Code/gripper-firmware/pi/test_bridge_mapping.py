"""No controller or hardware needed:   python3 pi/test_bridge_mapping.py"""
import unittest
from dataclasses import replace
from gamepad_bridge import Mapper, Pad, dz

NEUTRAL = Pad()
def cmds(out, target=None):
    return [l for t, l in out if target is None or t == target]

class MapperTests(unittest.TestCase):
    def setUp(self):
        self.m = Mapper()

    def test_deadzone_rescales(self):
        self.assertEqual(dz(0.10, 0.15), 0.0)
        self.assertAlmostEqual(dz(1.0, 0.15), 1.0)
        self.assertAlmostEqual(dz(-0.575, 0.15), -0.5)

    def test_idle_sends_nothing(self):
        self.assertEqual(self.m.update(NEUTRAL, 0.0), [])

    def test_triggers_and_bumpers(self):
        out = cmds(self.m.update(replace(NEUTRAL, lt=1.0, rt=1.0, rb=True), 0.0), "arm")
        self.assertIn("JOG SH 1.00", out)
        self.assertIn("JOG EL -1.00", out)      # RB reverses elbow only

    def test_sticks_map_to_base_and_wrist(self):
        out = cmds(self.m.update(replace(NEUTRAL, rx=1.0, ly=-1.0, lx=1.0), 0.0))
        self.assertIn("JOG BASE 1.00", out)
        self.assertIn("JOG PITCH 1.00", out)    # stick up (SDL negative) = positive pitch
        self.assertIn("JOG ROLL 1.00", out)

    def test_jog_streams_then_zero_once_on_release(self):
        held = replace(NEUTRAL, rx=1.0)
        self.assertEqual(cmds(self.m.update(held, 0.0)), ["JOG BASE 1.00"])
        self.assertEqual(cmds(self.m.update(held, 0.04)), ["JOG BASE 1.00"])
        self.assertEqual(cmds(self.m.update(NEUTRAL, 0.08)), ["JOG BASE 0"])
        self.assertEqual(cmds(self.m.update(NEUTRAL, 0.12)), [])

    def test_buttons_are_edge_triggered(self):
        pressed = replace(NEUTRAL, a=True)
        self.assertEqual(cmds(self.m.update(pressed, 0.0)), ["HOME"])
        self.assertEqual(cmds(self.m.update(pressed, 0.04)), [])      # held: no repeat
        self.m.update(NEUTRAL, 0.08)
        self.assertEqual(cmds(self.m.update(pressed, 0.12)), ["HOME"])

    def test_start_enables(self):
        self.assertEqual(cmds(self.m.update(replace(NEUTRAL, start=True), 0.0)), ["EN 1"])

    def test_y_twice_resets_zero(self):
        y = replace(NEUTRAL, y=True)
        self.assertEqual(cmds(self.m.update(y, 1.0)), ["ZERO"])
        self.m.update(NEUTRAL, 1.1)
        self.assertEqual(cmds(self.m.update(y, 1.3)), ["ZERO RESET"])
        self.m.update(NEUTRAL, 1.4)
        self.assertEqual(cmds(self.m.update(y, 3.0)), ["ZERO"])       # too slow: plain zero again

    def test_speed_clamped(self):
        up, down = replace(NEUTRAL, up=True), replace(NEUTRAL, down=True)
        for _ in range(10):
            self.m.update(up, 0); self.m.update(NEUTRAL, 0)
        self.assertEqual(self.m.speed, 1.0)
        for _ in range(20):
            self.m.update(down, 0); self.m.update(NEUTRAL, 0)
        self.assertEqual(self.m.speed, 0.1)

    def test_valve_select_and_toggle(self):
        x, g = replace(NEUTRAL, x=True), replace(NEUTRAL, guide=True)
        self.assertEqual(cmds(self.m.update(g, 0), "dispenser"), ["VALVE 0 1"])
        self.m.update(NEUTRAL, 0)
        out = cmds(self.m.update(x, 0), "dispenser")                   # switching closes the open one
        self.assertEqual(out, ["VALVE 0 0"])
        self.m.update(NEUTRAL, 0)
        self.assertEqual(cmds(self.m.update(g, 0), "dispenser"), ["VALVE 1 1"])
        self.m.update(NEUTRAL, 0)
        self.assertEqual(cmds(self.m.update(g, 0), "dispenser"), ["VALVE 1 0"])

    def test_valves_wrap_around(self):
        x = replace(NEUTRAL, x=True)
        for _ in range(3):
            self.m.update(x, 0); self.m.update(NEUTRAL, 0)
        self.assertEqual(self.m.valve, 0)

    def test_b_stops_everything_and_latches_motion(self):
        self.m.update(replace(NEUTRAL, guide=True), 0)                 # valve open
        self.m.update(NEUTRAL, 0)
        held = replace(NEUTRAL, lt=1.0)
        self.m.update(held, 0.1)
        out = self.m.update(replace(held, b=True), 0.2)
        self.assertIn("STOP", cmds(out, "arm"))
        self.assertIn("CLOSEALL", cmds(out, "dispenser"))
        self.assertIn("JOG SH 0", cmds(out, "arm"))                    # trigger still held, but silenced
        self.assertEqual([c for c in cmds(self.m.update(held, 0.3)) if c.startswith("JOG SH 1")], [])
        self.m.update(NEUTRAL, 0.4)                                    # let go of everything -> unlatched
        self.assertIn("JOG SH 1.00", cmds(self.m.update(held, 0.5)))

    def test_controller_loss_stops_once(self):
        self.m.update(NEUTRAL, 0)
        out = self.m.lost()
        self.assertIn("STOP", cmds(out)); self.assertIn("CLOSEALL", cmds(out))
        self.assertEqual(self.m.lost(), [])                            # not spammed
        self.assertEqual(Mapper().lost(), [])                          # never connected: nothing to stop

if __name__ == "__main__":
    unittest.main(verbosity=1)
