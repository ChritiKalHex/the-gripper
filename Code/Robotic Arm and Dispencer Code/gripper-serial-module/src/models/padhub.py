"""
Everything between "Viam input controller events" and "commands for the ESPs", minus Viam itself
(no imports of it here), so it is unit-testable with plain dicts.

  events  --pad_from_events-->  Pad  --PadHub (picks the active controller)-->  Mapper  -->  (target, line)
                                                                                    --translate-->  do_command dicts

"Last command wins": with the physical gamepad AND the dashboard's web gamepad both configured, whichever one
most recently CHANGED (moved a stick past its deadzone, pressed or released a button) is the active one.
Stick drift inside the deadzone never steals control, and a B press from either source always wins because
a press is a change.
"""
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from .mapper import DEADZONE, TRIGGER_DEADZONE, Mapper, Pad, dz

# Viam control name -> Pad button field. (Xbox layout; ButtonMenu is the round Xbox/Guide button.)
BUTTONS = {
    "ButtonSouth": "a", "ButtonEast": "b", "ButtonWest": "x", "ButtonNorth": "y",
    "ButtonLT": "lb", "ButtonRT": "rb",
    "ButtonSelect": "back", "ButtonStart": "start", "ButtonMenu": "guide",
}
Events = Mapping[str, Tuple[str, float]]      # control -> (event type, value)


def pad_from_events(events: Events, invert: Iterable[str] = (), trigger_signed: bool = False,
                    hat_up_is_negative: bool = True) -> Optional[Pad]:
    """Viam's get_events() result -> Pad. Returns None if the controller reports Disconnect.

    Mapper expects SDL conventions: stick up = NEGATIVE ly, triggers 0..1. `invert` flips named axes
    ('lx','ly','rx','ry') if your controller reports them the other way round (check with the teleop `pad` command).
    Triggers are clamped to >= 0 on purpose: if a driver reports a resting trigger as -1, clamping makes it
    read 0 instead of full-speed-in-reverse."""
    if any(ev[0] == "Disconnect" for ev in events.values()):
        return None
    inv = set(invert)

    def axis(name: str, field: str) -> float:
        v = float(events.get(name, ("", 0.0))[1])
        v = max(-1.0, min(1.0, v))
        return -v if field in inv else v

    def trigger(name: str) -> float:
        v = float(events.get(name, ("", 0.0))[1])
        if trigger_signed:
            v = (v + 1.0) / 2.0
        return max(0.0, min(1.0, v))

    def held(name: str) -> bool:
        return float(events.get(name, ("", 0.0))[1]) > 0.5

    p = Pad(lx=axis("AbsoluteX", "lx"), ly=axis("AbsoluteY", "ly"),
            rx=axis("AbsoluteRX", "rx"), ry=axis("AbsoluteRY", "ry"),
            lt=trigger("AbsoluteZ"), rt=trigger("AbsoluteRZ"))
    for control, field in BUTTONS.items():
        setattr(p, field, held(control))
    hx = float(events.get("AbsoluteHat0X", ("", 0.0))[1])
    hy = float(events.get("AbsoluteHat0Y", ("", 0.0))[1])
    if not hat_up_is_negative:
        hy = -hy
    p.left, p.right, p.up, p.down = hx < -0.5, hx > 0.5, hy < -0.5, hy > 0.5
    return p


def signature(p: Pad) -> tuple:
    """What counts as 'the operator did something': deadzoned axes (rounded) + every button."""
    return (round(dz(p.lx, DEADZONE), 2), round(dz(p.ly, DEADZONE), 2),
            round(dz(p.rx, DEADZONE), 2), round(dz(p.ry, DEADZONE), 2),
            round(dz(p.lt, TRIGGER_DEADZONE), 2), round(dz(p.rt, TRIGGER_DEADZONE), 2),
            p.a, p.b, p.x, p.y, p.lb, p.rb, p.back, p.start, p.guide, p.up, p.down, p.left, p.right)


class PadHub:
    """Several controllers in, one command stream out. step() every ~40 ms with {source name: Pad or None}."""

    def __init__(self, mapper: Optional[Mapper] = None):
        self.mapper = mapper or Mapper()
        self.active: Optional[str] = None
        self._sig: Dict[str, Optional[tuple]] = {}
        self._prev: Dict[str, Optional[Pad]] = {}
        self.last_change: Dict[str, float] = {}

    def step(self, pads: Mapping[str, Optional[Pad]], now: float) -> List[Tuple[str, str]]:
        out: List[Tuple[str, str]] = []
        changed: List[str] = []
        for name, pad in pads.items():
            if pad is None:                                          # unplugged / disconnected / unreachable
                if name == self.active:
                    out += self.mapper.lost()                        # STOP + CLOSEALL, once
                    self.active = None
                self._sig[name], self._prev[name] = None, None
                continue
            sig = signature(pad)
            if self._sig.get(name) is None:                          # first look after (re)connect: just remember it
                self._sig[name], self._prev[name] = sig, pad
                continue
            if sig != self._sig[name]:
                self._sig[name] = sig
                self.last_change[name] = now
                changed.append(name)

        if changed:
            new = max(changed, key=lambda n: self.last_change[n])    # tie -> later in the list wins
            if new != self.active:
                if self.active is None:
                    out += self.mapper.startup()
                # Edge detection must compare against the NEW source's previous snapshot, otherwise (a) a button the
                # other pad happens to be holding looks like a fresh press, and (b) the press that just took control
                # (e.g. B) would be swallowed.
                self.mapper.prev = self._prev.get(new) or Pad()
                self.active = new

        if self.active is not None and pads.get(self.active) is not None:
            out += self.mapper.update(pads[self.active], now)

        for name, pad in pads.items():
            if pad is not None:
                self._prev[name] = pad
        return out


# ---------------------------------------------------------------------------------------------------------
def translate(target: str, line: str) -> Optional[Tuple[str, Dict[str, Any]]]:
    """Mapper's text line -> (resource role, do_command dict) in dispatch.py's vocabulary.
    Returns None for 'info' lines (those are just log messages)."""
    if target == "info":
        return None
    parts = line.split()
    verb = parts[0].upper()
    if target == "arm":
        if verb == "JOG":
            return "arm", {"command": "jog", "axis": parts[1], "value": float(parts[2])}
        if verb == "EN":
            if parts[1] == "TOGGLE":
                return "arm", {"command": "toggle_enable"}
            return "arm", {"command": "enable", "value": parts[1] == "1"}
        if verb == "CLAWSTEP":
            return "arm", {"command": "claw_step", "delta": float(parts[1])}
        if verb == "SPEED":
            return "arm", {"command": "speed", "value": float(parts[1])}
        if verb == "STOP":
            return "arm", {"command": "stop"}
        if verb == "HOME":
            return "arm", {"command": "home"}
        if verb == "ZERO":
            return "arm", {"command": "zero_reset" if len(parts) > 1 else "zero"}
    if target == "dispenser":
        if verb == "CLOSEALL":
            return "dispenser", {"command": "close_all"}
        if verb == "VALVE":
            return "dispenser", {"command": "valve", "index": int(parts[1]), "open": parts[2] == "1"}
    raise ValueError(f"cannot translate {target}: {line!r}")


class JogDedup:
    """The module's EspLink already re-sends a held jog every 100 ms and expires it after 1 s of silence, so
    teleop only needs to speak up when a jog CHANGES, plus a keepalive well inside that 1 s."""

    def __init__(self, keepalive_s: float = 0.4):
        self.keepalive_s = keepalive_s
        self._last: Dict[str, Tuple[float, float]] = {}

    def reset(self) -> None:
        self._last.clear()

    def should_send(self, cmd: Mapping[str, Any], now: float) -> bool:
        name = cmd.get("command")
        if name in ("stop", "close_all"):
            self._last.clear()
            return True
        if name != "jog":
            return True
        axis, value = str(cmd["axis"]), float(cmd["value"])
        prev = self._last.get(axis)
        if prev is not None and prev[0] == value and now - prev[1] < self.keepalive_s:
            return False
        self._last[axis] = (value, now)
        return True