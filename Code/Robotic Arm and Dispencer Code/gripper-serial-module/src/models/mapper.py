"""
Controller logic: a Pad snapshot in, text commands out. NO Viam, NO serial, NO pygame: unit-testable.

pi/controller_bridge.py (laptop tool) keeps its own copy of this mapping. Edit the mapping HERE for the Viam
module.

CONTROLS
  LT / RT          jog shoulder / elbow         LB / RB    reverse LT / RT while held
  Right stick X    base                         Left stick up/down = pitch, left/right = roll
  Start            enable / disable motors      B          STOP everything (also closes valves)
  A                wrist: set home here         Y          wrist: set zero here (twice = back to home)
  D-pad up/down    speed +/- 10%                D-pad left/right   claw servo (hold to move)
  X                select next valve            Guide      open/close the selected valve
  Back             log status
After B, sticks/triggers/claw are ignored until you let go of all of them.
"""
from dataclasses import dataclass

# ------------------------------- tuning --------------------------------------
DEADZONE = 0.15            # sticks
TRIGGER_DEADZONE = 0.05
SEND_HZ = 25               # firmware drops a jog after 250 ms; 25 Hz is comfortably inside that
PING_PERIOD_S = 0.3        # dispenser closes its valves if silent for 1 s
DOUBLE_PRESS_S = 0.5       # Y twice within this = reset zero to home
SPEED_STEP = 0.1
NUM_VALVES = 3
CLAW_RATE_DPS = 60.0       # claw servo speed while D-pad left/right is held, degrees per second
CLAW_NUDGE_DEG = 2         # movement from a single tap
# Flip a sign here if an axis moves the wrong way (or flip invertDir in the firmware's config.h).
# CLAW: +1 means D-pad RIGHT increases the servo angle.
SIGN = {"SH": 1, "EL": 1, "BASE": 1, "PITCH": 1, "ROLL": 1, "CLAW": 1}


# ------------------------- pure logic (unit tested) -------------------------
@dataclass
class Pad:
    """One normalized snapshot of the controller. Sticks -1..1 (SDL: up = negative), triggers 0..1."""
    lx: float = 0.0; ly: float = 0.0; rx: float = 0.0; ry: float = 0.0
    lt: float = 0.0; rt: float = 0.0
    a: bool = False; b: bool = False; x: bool = False; y: bool = False
    lb: bool = False; rb: bool = False
    back: bool = False; start: bool = False; guide: bool = False
    up: bool = False; down: bool = False; left: bool = False; right: bool = False


def dz(v: float, zone: float) -> float:
    """Deadzone that rescales, so output still ramps smoothly from 0 to 1."""
    a = abs(v)
    if a <= zone:
        return 0.0
    return (1.0 if v > 0 else -1.0) * min(1.0, (a - zone) / (1.0 - zone))


class Mapper:
    """Turns pad snapshots into (target, line) pairs. target = 'arm' | 'dispenser' | 'info'."""

    def __init__(self, num_valves: int = NUM_VALVES):
        self.num_valves = num_valves
        self.speed = 0.5
        self.valve = 0
        self.valve_open = False
        self.prev = Pad()
        self.last_jog = {}
        self.last_y = -1e9
        self.latched = False        # set by B: ignore motion inputs until everything is neutral
        self.connected = False
        self.claw_dir = 0           # -1 / 0 / +1 while a D-pad left/right is being held
        self.claw_t = 0.0
        self.claw_owed = 0.0        # fraction of a degree not yet sent

    def startup(self):
        return [("arm", f"SPEED {self.speed:.2f}")]

    def lost(self):
        """Controller disappeared. Stop everything once."""
        if not self.connected:
            return []
        self.connected = False
        self.valve_open = False
        self.last_jog = {}
        self.prev = Pad()
        self.latched = True
        self.claw_dir = 0
        return [("info", "controller lost: stopping"), ("arm", "STOP"), ("dispenser", "CLOSEALL")]

    def _hit(self, pad, name):  # rising edge
        return getattr(pad, name) and not getattr(self.prev, name)

    def _claw(self, pad: Pad, now: float):
        """Relative claw steps. The module adds them to the angle the ESP reports, so the dashboard
        slider and the D-pad never fight over a stale position."""
        direction = 0 if self.latched else (int(pad.right) - int(pad.left)) * SIGN["CLAW"]
        if direction == 0:
            self.claw_dir = 0
            return []
        if direction != self.claw_dir:                              # new press: small immediate nudge
            self.claw_dir, self.claw_t, self.claw_owed = direction, now, 0.0
            return [("arm", f"CLAWSTEP {direction * CLAW_NUDGE_DEG}")]
        self.claw_owed += CLAW_RATE_DPS * min(0.1, now - self.claw_t)    # cap: no jump after a stall
        self.claw_t = now
        step = int(self.claw_owed)
        if step == 0:
            return []
        self.claw_owed -= step
        return [("arm", f"CLAWSTEP {direction * step}")]

    def update(self, pad: Pad, now: float):
        out = []
        self.connected = True

        # ---- B first, so the latch applies on the very same cycle ----
        if self._hit(pad, "b"):
            out += [("arm", "STOP"), ("dispenser", "CLOSEALL")]
            self.valve_open = False
            self.latched = True

        # ---- continuous inputs -> JOG ----
        want = {
            "SH":    SIGN["SH"]    * dz(pad.lt, TRIGGER_DEADZONE) * (-1 if pad.lb else 1),
            "EL":    SIGN["EL"]    * dz(pad.rt, TRIGGER_DEADZONE) * (-1 if pad.rb else 1),
            "BASE":  SIGN["BASE"]  * dz(pad.rx, DEADZONE),
            "PITCH": SIGN["PITCH"] * dz(-pad.ly, DEADZONE),     # push up = positive
            "ROLL":  SIGN["ROLL"]  * dz(pad.lx, DEADZONE),
        }
        want = {k: round(v, 2) for k, v in want.items()}
        if self.latched and all(v == 0 for v in want.values()) and not (pad.left or pad.right):
            self.latched = False
        for ax, v in want.items():
            if self.latched:
                v = 0.0
            if v != 0:
                out.append(("arm", f"JOG {ax} {v:.2f}"))            # refreshed every cycle
            elif self.last_jog.get(ax, 0) != 0:
                out.append(("arm", f"JOG {ax} 0"))                  # once, on release
            self.last_jog[ax] = v
        out += self._claw(pad, now)

        # ---- buttons (edge-triggered) ----
        if self._hit(pad, "start"):
            out.append(("arm", "EN TOGGLE"))        # the module decides from what the ESP reports
        if self._hit(pad, "a"):
            out.append(("arm", "HOME"))
        if self._hit(pad, "y"):
            if now - self.last_y <= DOUBLE_PRESS_S:
                out.append(("arm", "ZERO RESET"))
                self.last_y = -1e9
            else:
                out.append(("arm", "ZERO"))
                self.last_y = now
        if self._hit(pad, "back"):
            out.append(("info", "@status"))
        if self._hit(pad, "up"):
            self.speed = min(1.0, round(self.speed + SPEED_STEP, 2))
            out.append(("arm", f"SPEED {self.speed:.2f}"))
            out.append(("info", f"speed {self.speed:.0%}"))
        if self._hit(pad, "down"):
            self.speed = max(0.1, round(self.speed - SPEED_STEP, 2))
            out.append(("arm", f"SPEED {self.speed:.2f}"))
            out.append(("info", f"speed {self.speed:.0%}"))
        if self._hit(pad, "x"):
            if self.valve_open:                                     # never leave the old one pouring
                out.append(("dispenser", f"VALVE {self.valve} 0"))
                self.valve_open = False
            self.valve = (self.valve + 1) % self.num_valves
            out.append(("info", f"valve {self.valve} selected"))
        if self._hit(pad, "guide"):
            self.valve_open = not self.valve_open
            out.append(("dispenser", f"VALVE {self.valve} {1 if self.valve_open else 0}"))
            out.append(("info", f"valve {self.valve} {'OPEN' if self.valve_open else 'closed'}"))

        self.prev = pad
        return out