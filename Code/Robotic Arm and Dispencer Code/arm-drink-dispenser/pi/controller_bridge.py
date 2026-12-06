#!/usr/bin/env python3
"""
Xbox controller -> text commands (Laptop or Raspberry Pi) -> the ESPs.   

    pip install pygame pyserial

    python3 controller_bridge.py --monitor                 # 1) check the controller is seen + mapped
    python3 controller_bridge.py --dry-run                 # 2) print commands, touch no hardware
    python3 controller_bridge.py --auto                    # 3) find both ESPs by asking them "ID?"
    python3 controller_bridge.py --arm /dev/ttyUSB0 --dispenser /dev/ttyUSB1    # or name the ports

Either ESP is optional: give only --arm and the valve buttons just do nothing.
Close the PlatformIO monitor first; only one program can hold a serial port.

CONTROLS (all of this lives in Mapper.update below; edit freely)
  LT / RT               jog shoulder / elbow         LB / RB    reverse LT / RT while held
  Right stick X-axis    base                         Left stick up/down = pitch, left/right = roll
  Start                 enable motors                B          STOP everything (also closes valves)
  A                     wrist: set home here         Y          wrist: set zero here (twice = back to home)
  D-pad up/down         speed +/- 10%                Back       print status
  X                     select next valve            Guide      open/close the selected valve
After B, sticks/triggers are ignored until you let go of all of them.
"""
import argparse
import os
import sys
import threading
import time
from dataclasses import dataclass

# ------------------------------- tuning --------------------------------------
DEADZONE = 0.15            # sticks
TRIGGER_DEADZONE = 0.05
SEND_HZ = 25               # firmware drops a jog after 250 ms; 25 Hz is comfortably inside that
PING_PERIOD_S = 0.3        # dispenser closes its valves if silent for 1 s
DOUBLE_PRESS_S = 0.5       # Y twice within this = reset zero to home
SPEED_STEP = 0.1
NUM_VALVES = 3
# Flip a sign here if an axis moves the wrong way (or flip invertDir in the firmware's config.h).
SIGN = {"SH": 1, "EL": 1, "BASE": 1, "PITCH": 1, "ROLL": 1}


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
        return [("info", "controller lost: stopping"), ("arm", "STOP"), ("dispenser", "CLOSEALL")]

    def _hit(self, pad, name):  # rising edge
        return getattr(pad, name) and not getattr(self.prev, name)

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
        if self.latched and all(v == 0 for v in want.values()):
            self.latched = False
        for ax, v in want.items():
            if self.latched:
                v = 0.0
            if v != 0:
                out.append(("arm", f"JOG {ax} {v:.2f}"))            # refreshed every cycle
            elif self.last_jog.get(ax, 0) != 0:
                out.append(("arm", f"JOG {ax} 0"))                  # once, on release
            self.last_jog[ax] = v

        # ---- buttons (edge-triggered) ----
        if self._hit(pad, "start"):
            out.append(("arm", "EN 1"))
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


# ------------------------------ serial side ---------------------------------
class Link:
    """One ESP. Prints anything interesting it says; remembers the latest STAT line."""

    def __init__(self, name, ser=None, verbose=False):
        self.name, self.ser, self.verbose = name, ser, verbose
        self.print_stat_until = 0.0
        self._stop = threading.Event()
        if ser is not None:
            threading.Thread(target=self._reader, daemon=True).start()

    def send(self, line):
        if self.ser is None:
            print(f"[{self.name}] > {line}")
        else:
            self.ser.write((line + "\n").encode())

    def _reader(self):
        while not self._stop.is_set():
            try:
                line = self.ser.readline().decode(errors="replace").strip()
            except Exception:
                return
            if not line:
                continue
            if line.startswith("STAT"):
                if time.time() < self.print_stat_until:
                    print(f"[{self.name}] {line}")
            elif line != "OK" or self.verbose:
                print(f"[{self.name}] {line}")

    def close(self):
        self._stop.set()
        if self.ser:
            try: self.ser.close()
            except Exception: pass


def open_port(path):
    import serial
    ser = serial.Serial(path, 115200, timeout=0.2)
    time.sleep(2.0)                      # opening the port resets the ESP; let it boot
    ser.reset_input_buffer()
    return ser


def find_boards():
    """Open every USB serial port, ask 'ID?', keep the ones that answer 'ID arm' / 'ID dispenser'."""
    import serial
    from serial.tools import list_ports
    found = {}
    for p in list_ports.comports():
        if p.vid is None:                                    # skip non-USB junk (Bluetooth, etc.)
            continue
        if sys.platform == "darwin" and not p.device.startswith("/dev/cu."):
            continue                                         # macOS lists each port twice (tty.* and cu.*)
        try:
            ser = serial.Serial(p.device, 115200, timeout=0.2)
        except Exception as e:
            print(f"  skip {p.device}: {e}")
            continue
        time.sleep(2.0)
        ser.reset_input_buffer()
        ser.write(b"ID?\n")
        name, end = None, time.time() + 1.5
        while time.time() < end and name is None:
            line = ser.readline().decode(errors="replace").strip()
            if line.startswith("ID "):
                name = line[3:].strip()
        if name in ("arm", "dispenser") and name not in found:
            print(f"  {p.device}: {name}")
            found[name] = ser
        else:
            print(f"  {p.device}: no ESP answer, ignoring")
            ser.close()
    return found


# ----------------------------- controller side ------------------------------
class PygamePad:
    """Reads the first connected controller through SDL's GameController layer, which gives the same
    Xbox layout on Linux and macOS (plain joystick indices differ per OS and per wired/Bluetooth)."""

    def __init__(self):
        os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")  # keep reading when unfocused
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        import pygame
        from pygame._sdl2 import controller
        self.pg, self.ctl = pygame, controller
        pygame.display.init()
        pygame.joystick.init()
        controller.init()
        self.c = None

    def _open(self):
        for i in range(self.ctl.get_count()):
            if self.ctl.is_controller(i):
                self.c = self.ctl.Controller(i)
                print(f"controller: {self.ctl.name_forindex(i)}")
                return True
        return False

    def read(self):
        """Returns a Pad, or None if no controller is connected."""
        pg = self.pg
        pg.event.pump()
        self.ctl.update()
        if self.c is None and not self._open():
            return None
        if not self.c.attached():
            self.c = None
            return None
        ax = lambda n: max(-1.0, min(1.0, self.c.get_axis(getattr(pg, n)) / 32767.0))
        bt = lambda n: bool(self.c.get_button(getattr(pg, n)))
        return Pad(
            lx=ax("CONTROLLER_AXIS_LEFTX"), ly=ax("CONTROLLER_AXIS_LEFTY"),
            rx=ax("CONTROLLER_AXIS_RIGHTX"), ry=ax("CONTROLLER_AXIS_RIGHTY"),
            lt=ax("CONTROLLER_AXIS_TRIGGERLEFT"), rt=ax("CONTROLLER_AXIS_TRIGGERRIGHT"),
            a=bt("CONTROLLER_BUTTON_A"), b=bt("CONTROLLER_BUTTON_B"),
            x=bt("CONTROLLER_BUTTON_X"), y=bt("CONTROLLER_BUTTON_Y"),
            lb=bt("CONTROLLER_BUTTON_LEFTSHOULDER"), rb=bt("CONTROLLER_BUTTON_RIGHTSHOULDER"),
            back=bt("CONTROLLER_BUTTON_BACK"), start=bt("CONTROLLER_BUTTON_START"),
            guide=bt("CONTROLLER_BUTTON_GUIDE"),
            up=bt("CONTROLLER_BUTTON_DPAD_UP"), down=bt("CONTROLLER_BUTTON_DPAD_DOWN"),
            left=bt("CONTROLLER_BUTTON_DPAD_LEFT"), right=bt("CONTROLLER_BUTTON_DPAD_RIGHT"),
        )


def monitor():
    """Print the pad's state whenever something changes. Use it to verify wiring/mapping/signs."""
    pad = PygamePad()
    print("Move sticks / press buttons. Ctrl-C to quit.")
    last, warned = None, False
    try:
        while True:
            p = pad.read()
            if p is None:
                if not warned:
                    n = pad.ctl.get_count()
                    msg = "no controller yet..." if n == 0 else \
                          f"{n} joystick(s) seen but SDL has no Xbox mapping for them"
                    print(msg); warned = True
            else:
                warned = False
                held = [k for k, v in vars(p).items() if isinstance(v, bool) and v]
                axes = {k: round(v, 2) for k, v in vars(p).items() if isinstance(v, float) and abs(v) > 0.05}
                cur = (tuple(held), tuple(sorted(axes.items())))
                if cur != last:
                    print("buttons:", held or "-", "| axes:", axes or "-")
                    last = cur
            time.sleep(0.04)
    except KeyboardInterrupt:
        pass


# ---------------------------------- main -------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--arm", help="serial port of the Arm ESP")
    ap.add_argument("--dispenser", help="serial port of the Dispenser ESP")
    ap.add_argument("--auto", action="store_true", help="find both ESPs by asking each port 'ID?'")
    ap.add_argument("--dry-run", action="store_true", help="print commands instead of sending them")
    ap.add_argument("--monitor", action="store_true", help="just show what the controller is doing")
    ap.add_argument("--verbose", action="store_true", help="also print OK acknowledgements")
    args = ap.parse_args()

    if args.monitor:
        return monitor()

    links = {}
    if args.dry_run:
        links = {"arm": Link("arm"), "dispenser": Link("dispenser")}
    elif args.auto:
        print("scanning serial ports (takes ~3 s per board)...")
        links = {n: Link(n, s, args.verbose) for n, s in find_boards().items()}
    else:
        if args.arm: links["arm"] = Link("arm", open_port(args.arm), args.verbose)
        if args.dispenser: links["dispenser"] = Link("dispenser", open_port(args.dispenser), args.verbose)
    if not links:
        sys.exit("No ESPs connected. Use --auto, --arm/--dispenser, or --dry-run.")
    print("connected:", ", ".join(links), "| Ctrl-C to quit")

    pad, mapper = PygamePad(), Mapper()

    def dispatch(cmds):
        for target, line in cmds:
            if target == "info":
                if line == "@status":
                    for l in links.values():
                        l.print_stat_until = time.time() + 0.4
                    if "dispenser" in links: links["dispenser"].send("STAT")
                else:
                    print(f"* {line}")
            elif target in links:
                links[target].send(line)

    dispatch(mapper.startup())
    period, next_ping, waiting = 1.0 / SEND_HZ, 0.0, False
    try:
        while True:
            t0 = time.monotonic()
            p = pad.read()
            if p is None:
                if not waiting:
                    print("waiting for controller (plug in / pair it)...")
                    waiting = True
                dispatch(mapper.lost())
            else:
                waiting = False
                dispatch(mapper.update(p, t0))
            if "dispenser" in links and t0 >= next_ping:
                links["dispenser"].send("PING")
                next_ping = t0 + PING_PERIOD_S
            time.sleep(max(0.0, period - (time.monotonic() - t0)))
    except KeyboardInterrupt:
        pass
    finally:
        dispatch([("arm", "STOP"), ("dispenser", "CLOSEALL")])
        time.sleep(0.1)
        for l in links.values():
            l.close()
        print("bye")


if __name__ == "__main__":
    main()