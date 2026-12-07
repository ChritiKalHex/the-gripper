"""
SKELETON: calibrate the joint pots and use them to correct the open-loop shoulder/elbow position.
Pure Python (no Viam, no serial) so it is unit-testable. Wired into dispatch.py as the pot_* commands.

Two separate things are learned per joint, from the SAME calibration poses:
  1. pot mV   -> joint angle (deg)      (least-squares line through your captured points)
  2. joint angle (deg) -> actuator mm   (piecewise-linear through your captured points)
Then `pot_sync` reads the pot, works out where the actuator MUST be, and tells the firmware (SETPOS) so the
step counter stops drifting. Stepper position is otherwise open-loop: lost steps = silent error.

TODO(you), because only the real arm knows:
  * mm_from_deg is interpolation between your poses. The true relation is a law-of-cosines curve set by the
    actuator's mounting geometry (and kinematics.h will have it). Replace mm_from_deg() with that when ready;
    nothing else changes. More poses = a better interpolation until then.
  * 'mm' means extension from the fully RETRACTED end stop, so it lines up with the soft limits in config.h.
"""
import json
import os
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple

JOINTS = ("SH", "EL")
INDEX = {"SH": 0, "EL": 1}          # position in STAT's pot=/pos= lists


@dataclass
class Point:
    mv: float                        # filtered pot reading, millivolts (average over ~1 s)
    deg: float                       # TRUE joint angle at that pose (measure it: inclinometer / protractor)
    mm: Optional[float] = None       # TRUE actuator extension from retracted (ruler/calipers); None = unknown


class PotCalibration:
    def __init__(self, path: Optional[str] = None):
        self.path = path
        self.points: Dict[str, List[Point]] = {j: [] for j in JOINTS}
        self.load()

    # -------------------------------------------------------------- persistence
    def load(self) -> None:
        if not self.path or not os.path.exists(self.path):
            return
        try:
            with open(self.path) as f:
                raw = json.load(f)
            for j in JOINTS:
                self.points[j] = [Point(**p) for p in raw.get(j, [])]
        except (OSError, ValueError, TypeError):
            pass                                            # a corrupt file just means "start over"

    def save(self) -> None:
        if not self.path:
            return
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump({j: [asdict(p) for p in self.points[j]] for j in JOINTS}, f, indent=1)
        os.replace(tmp, self.path)

    # -------------------------------------------------------------- editing
    def add(self, joint: str, mv: float, deg: float, mm: Optional[float] = None) -> int:
        self.points[joint].append(Point(mv, deg, mm))
        self.save()
        return len(self.points[joint])

    def clear(self, joint: str) -> None:
        self.points[joint] = []
        self.save()

    # -------------------------------------------------------------- math
    def fit(self, joint: str) -> Optional[Tuple[float, float]]:
        """deg = gain * mv + offset, least squares. None until there are 2 points with different mV."""
        pts = self.points[joint]
        if len(pts) < 2:
            return None
        n = len(pts)
        mx = sum(p.mv for p in pts) / n
        my = sum(p.deg for p in pts) / n
        sxx = sum((p.mv - mx) ** 2 for p in pts)
        if sxx < 1.0:                                       # all captured at the same voltage: can't fit a line
            return None
        gain = sum((p.mv - mx) * (p.deg - my) for p in pts) / sxx
        return gain, my - gain * mx

    def deg_from_mv(self, joint: str, mv: float) -> Optional[float]:
        f = self.fit(joint)
        return None if f is None else f[0] * mv + f[1]

    def fit_error_deg(self, joint: str) -> Optional[float]:
        """Worst disagreement between the fitted line and your captured poses. Big = bad measurement or a flaky pot."""
        f = self.fit(joint)
        if f is None:
            return None
        return max(abs(f[0] * p.mv + f[1] - p.deg) for p in self.points[joint])

    def mm_from_deg(self, joint: str, deg: float, extrapolate_deg: float = 3.0) -> Optional[float]:
        """Interpolate actuator mm between captured poses. Refuses to guess far outside them."""
        pts = sorted((p for p in self.points[joint] if p.mm is not None), key=lambda p: p.deg)
        if len(pts) < 2:
            return None
        if deg < pts[0].deg - extrapolate_deg or deg > pts[-1].deg + extrapolate_deg:
            return None
        lo, hi = (pts[0], pts[1]) if deg <= pts[0].deg else (pts[-2], pts[-1]) if deg >= pts[-1].deg else \
                 next((a, b) for a, b in zip(pts, pts[1:]) if a.deg <= deg <= b.deg)
        if hi.deg == lo.deg:
            return lo.mm
        return lo.mm + (deg - lo.deg) * (hi.mm - lo.mm) / (hi.deg - lo.deg)

    # -------------------------------------------------------------- reporting
    def snippet(self) -> str:
        """Paste into src/arm/config.h to bake the pot calibration into the firmware (optional: pot_sync works without)."""
        lines = []
        for joint, fn in (("SH", "shoulderPotCal"), ("EL", "elbowPotCal")):
            f = self.fit(joint)
            if f is None:
                lines.append(f"// {joint}: need >= 2 captured points")
                continue
            gain, off = f
            a, b = 500.0, 2500.0
            lines.append(f"inline AngleCal {fn}() {{ AngleCal c; c.rawA = {a:.0f}; c.degA = {gain*a+off:.2f}; "
                         f"c.rawB = {b:.0f}; c.degB = {gain*b+off:.2f}; return c; }}")
        return "\n".join(lines)

    def summary(self) -> Dict[str, object]:
        out: Dict[str, object] = {}
        for j in JOINTS:
            f = self.fit(j)
            out[j] = {"points": [asdict(p) for p in self.points[j]],
                      "deg_per_mv": None if f is None else round(f[0], 5),
                      "fit_error_deg": None if f is None else round(self.fit_error_deg(j), 2),
                      "ready_for_sync": f is not None and sum(p.mm is not None for p in self.points[j]) >= 2}
        return out
