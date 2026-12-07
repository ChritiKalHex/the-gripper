#!/usr/bin/env python3
"""
Stand-in for Viam wrap code.

  pip install pyserial
  python3 serial_repl.py /dev/ttyACM0            # (or /dev/serial/by-id/usb-...)

Type protocol lines exactly as the firmware expects them:
  ID?        EN 1        MOVE EL 20        STOP
Extra helper (streams a jog at 20 Hz, like a held stick would):
  jog SH 0.5 2      -> JOG SH 0.5 repeated for 2 seconds, then JOG SH 0
Incoming lines are printed as they arrive; STAT telemetry is shown dimmed.
Ctrl-C sends STOP before exiting.
"""
import sys, threading, time
import serial

def reader(ser, stop):
    while not stop.is_set():
        try:
            line = ser.readline().decode(errors="replace").rstrip()
        except serial.SerialException:
            break
        if not line:
            continue
        print(f"\033[2m{line}\033[0m" if line.startswith("STAT") else line)

def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ser = serial.Serial(sys.argv[1], 115200, timeout=0.2)
    stop = threading.Event()
    threading.Thread(target=reader, args=(ser, stop), daemon=True).start()
    time.sleep(1.5)                      # ESP resets when the port opens
    ser.write(b"ID?\n")
    try:
        for raw in sys.stdin:
            parts = raw.split()
            if len(parts) == 4 and parts[0].lower() == "jog":
                _, axis, v, secs = parts
                end = time.time() + float(secs)
                while time.time() < end:
                    ser.write(f"JOG {axis} {v}\n".encode()); time.sleep(0.05)
                ser.write(f"JOG {axis} 0\n".encode())
            elif parts:
                ser.write((raw.strip() + "\n").encode())
    except KeyboardInterrupt:
        pass
    finally:
        ser.write(b"STOP\n"); stop.set(); ser.close()

if __name__ == "__main__":
    main()
