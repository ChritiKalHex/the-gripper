"""Turns "the tag is here in the camera" into arm positions. Pure math: no Viam, camera or serial imports.

Every number that has to be measured on the real arm starts out missing. Until all of them are in the
Viam config, plan() refuses, so the arm can never be sent somewhere based on a placeholder.

All [x, y] points are mm, side view, in ONE pose (the reference pose): x = out from the base's turning axis,
y = up. Read them off the current CAD. The points in move_to_position.py don't match it.
"""

import math
from typing import Any, Dict, List, Mapping, Sequence

from .kinematics import TwoActuatorArm

# attribute name -> what it is (shown on the dashboard while it's missing)
MEASURE = {
    "camera_to_claw_mm": "claw grip point from the camera lens: {right, down, forward}",
    "tip_to_claw_mm": "how far the grip point sticks out past the arm tip",
    "p": "[x, y] shoulder pivot (top axle of the triangle plate)",
    "b": "[x, y] lower pivot of the shoulder actuator",
    "y0": "[x, y] where the shoulder actuator meets the upper arm, reference pose",
    "x0": "[x, y] elbow pivot, reference pose",
    "m2": "[x, y] motor end of the elbow screw, reference pose",
    "z_end": "[x, y] where the elbow screw meets the forearm, reference pose",
    "tip": "[x, y] arm tip, reference pose",
    "reference_pos": "{SH, EL} firmware positions when the arm is in the reference pose",
    "base_sign": "1 if positive BASE turns toward the camera's right, else -1",
    "pitch_sign": "1 if positive PITCH tilts the claw up, else -1",
}
DEFAULT_LIMITS = {"SH": (-100.0, 100.0), "EL": (-100.0, 100.0), "PITCH": (-45.0, 45.0)}


def _numbers(value: Any, keys: Sequence) -> List[float]:
    out = [float(value[k]) for k in keys]
    if not all(math.isfinite(v) for v in out):
        raise ValueError("not a finite number")
    return out


class Planner:
    def __init__(self, attrs: Mapping[str, Any]):
        """Raises ValueError if something is present but malformed. Missing is fine (see .missing)."""
        self.missing = [name for name in MEASURE if attrs.get(name) is None]
        v: Dict[str, Any] = {}
        shapes = {
            "camera_to_claw_mm": ("right", "down", "forward"),
            **{k: (0, 1) for k in ("p", "b", "y0", "x0", "m2", "z_end", "tip")},
            "reference_pos": ("SH", "EL"),
        }
        for name in MEASURE:
            if name in self.missing:
                continue
            try:
                v[name] = _numbers(attrs[name], shapes[name]) if name in shapes else float(attrs[name])
            except (TypeError, ValueError, KeyError, IndexError):
                raise ValueError(f"attribute '{name}' should be: {MEASURE[name]}")
            if name.endswith("_sign") and v[name] not in (1.0, -1.0):
                raise ValueError(f"attribute '{name}' must be 1 or -1")
        self.v = v
        try:
            self.standoff = float(attrs.get("standoff_mm", 50.0))
            limits = attrs.get("limits", {})
            self.limits = {
                k: tuple(_numbers(limits[k], (0, 1))) if k in limits else d
                for k, d in DEFAULT_LIMITS.items()
            }
        except (TypeError, ValueError, KeyError, IndexError):
            raise ValueError("'standoff_mm' must be a number and 'limits' like {\"SH\": [-100, 100]}")
        if not self.standoff >= 0:
            raise ValueError("'standoff_mm' must be 0 or more")

        self.arm = None
        if not self.missing:
            self.arm = TwoActuatorArm(*(v[k] for k in ("p", "b", "y0", "x0", "m2", "z_end", "tip")))

    def from_claw(self, tvec: Sequence[float]) -> List[float]:
        """Tag position seen from the claw (right, down, forward), mm."""
        return [float(t) - c for t, c in zip(tvec, self.v["camera_to_claw_mm"])]

    def plan(self, tvec: Sequence[float], pos: Sequence[float]) -> Dict[str, float]:
        """Absolute firmware targets that put the claw `standoff` mm short of the tag.

        tvec: tag in camera axes, mm. pos: firmware SH, EL, BASE, PITCH, ROLL right now, with the wrist zero
        reset to home (the firmware's pitch limits count from home, but MOVE counts from zero).
        Assumes the claw is level, un-rolled and pointing straight out from the base right now; the wrist
        pitch is then changed to cancel the forearm's tilt, so it ends up level too.
        Raises ValueError with a readable reason if it can't be done.
        """
        if self.missing:
            raise ValueError("not set up yet, missing: " + ", ".join(self.missing))
        v, arm = self.v, self.arm
        ref_sh, ref_el = v["reference_pos"]
        now = arm.solve(pos[0] - ref_sh, pos[1] - ref_el)
        if now is None:
            raise ValueError("the arm's current position doesn't fit the geometry; check reference_pos")

        right, down, forward = self.from_claw(tvec)
        reach = v["tip_to_claw_mm"]
        out = now["tip"][0] + reach + forward  # distance from the base axis, straight ahead
        if out <= 0:
            raise ValueError("the tag is behind the arm")
        turn = math.degrees(math.atan2(right, out))
        target = (math.hypot(out, right) - self.standoff - reach, now["tip"][1] - down)

        (sh_lo, sh_hi), (el_lo, el_hi) = self.limits["SH"], self.limits["EL"]
        here = (pos[0] - ref_sh, pos[1] - ref_el)
        sol = arm.inverse(target, (sh_lo - ref_sh, sh_hi - ref_sh), (el_lo - ref_el, el_hi - ref_el), prefer=here)
        if sol is None or sol[0] == "unreachable":
            off = f" (closest is {sol[3]:.0f} mm away)" if sol else ""
            raise ValueError(f"out of reach: x={target[0]:.0f}, y={target[1]:.0f} mm{off}")

        tilt = math.degrees(arm.solve(sol[0], sol[1])["theta2"] - now["theta2"])
        pitch = pos[3] - v["pitch_sign"] * tilt
        lo, hi = self.limits["PITCH"]
        if not lo <= pitch <= hi:
            raise ValueError(f"the wrist would need to pitch to {pitch:.0f} deg to stay level (limit {lo:.0f} to {hi:.0f})")
        return {
            "SH": round(sol[0] + ref_sh, 2),
            "EL": round(sol[1] + ref_el, 2),
            "BASE": round(pos[2] + v["base_sign"] * turn, 2),
            "PITCH": round(pitch, 2),
        }
