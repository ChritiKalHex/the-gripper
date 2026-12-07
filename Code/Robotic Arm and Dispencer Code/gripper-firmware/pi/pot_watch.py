#!/usr/bin/env python3
"""
Live view of the two joint-angle pots, from the Arm ESP's STAT lines.

    pip install pyserial
    python3 pi/pot_watch.py /dev/ttyACM0        (find the port with: pio device list)

Close the PlatformIO monitor first (one program per serial port).
Turn each pot slowly through its whole range. For each pot you'll see the live value plus the
min / max / span seen so far, and roughly how many degrees of pot rotation that span means.
Ctrl-C prints a summary.
"""
import re
import sys
import serial

# matches the tail of the firmware's STAT line:  pot=1650,1648 ang=34.2,-3.0,31.2 ok=1,1
STAT = re.compile(r"pot=(-?[\d.]+),(-?[\d.]+)\s+ang=\S+\s+ok=(\d),(\d)")
DEG_PER_MV = 333.3 / 3300.0      # Murata SV01 on a 3.3 V supply: ~0.1 degree per mV (approximate)
NAMES = ("SHOULDER", "ELBOW")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ser = serial.Serial()
    ser.port, ser.baudrate, ser.timeout = sys.argv[1], 115200, 0.5
    ser.dtr = False          # keep DTR/RTS low: on an ESP32-S3 they can reset it into download mode
    ser.rts = False
    ser.open()

    lo, hi, ok_ever_bad = [None, None], [None, None], [False, False]
    print("Reading... turn the pots. (Ctrl-C to stop)\n")
    try:
        while True:
            line = ser.readline().decode(errors="replace")
            m = STAT.search(line)
            if not m:
                if line.strip() and not line.startswith("STAT"):
                    print("\n" + line.strip())        # show ESP messages (boot text, errors)
                continue
            mv = [float(m.group(1)), float(m.group(2))]
            ok = [m.group(3) == "1", m.group(4) == "1"]
            parts = []
            for i in range(2):
                lo[i] = mv[i] if lo[i] is None else min(lo[i], mv[i])
                hi[i] = mv[i] if hi[i] is None else max(hi[i], mv[i])
                if not ok[i]:
                    ok_ever_bad[i] = True
                span = hi[i] - lo[i]
                parts.append(f"{NAMES[i][:2]} {mv[i]:6.0f} mV  [{lo[i]:.0f}..{hi[i]:.0f} span {span:.0f} ~{span * DEG_PER_MV:3.0f} deg] "
                             f"{'ok ' if ok[i] else 'BAD'}")
            print("\r" + "  |  ".join(parts) + "   ", end="", flush=True)
    except KeyboardInterrupt:
        print("\n")
        for i in range(2):
            if lo[i] is None:
                print(f"{NAMES[i]}: no data received")
                continue
            span = hi[i] - lo[i]
            print(f"{NAMES[i]}: {lo[i]:.0f}..{hi[i]:.0f} mV, span {span:.0f} mV (~{span * DEG_PER_MV:.0f} deg of pot rotation)"
                  + ("   <-- reading was flagged BAD at some point (hit a rail?)" if ok_ever_bad[i] else ""))
    finally:
        ser.close()


if __name__ == "__main__":
    main()
