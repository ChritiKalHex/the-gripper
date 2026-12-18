"""A fake ESP on a pseudo-terminal, speaking the real firmware's text protocol."""
import os
import pty
import threading
import time


class FakeEsp:
    def __init__(self, role="arm", stat_hz=20, enabled_start=False):
        self.role, self.enabled, self.lines = role, enabled_start, []
        self.master, slave = pty.openpty()
        self.path = os.ttyname(slave)
        self._slave = slave
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self.stat_hz = stat_hz
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=self._stat, daemon=True).start()

    def _write(self, text):
        try:
            os.write(self.master, text.encode())
        except OSError:
            pass

    def _read(self):
        buf = b""
        while not self._stop.is_set():
            try:
                buf += os.read(self.master, 256)
            except OSError:
                return
            while b"\n" in buf:
                raw, buf = buf.split(b"\n", 1)
                line = raw.decode().strip()
                with self._lock:
                    self.lines.append(line)
                self._reply(line)

    def _reply(self, line):
        if line == "ID?":
            self._write(f"ID {self.role}\n")
        elif line == "PING":
            self._write("PONG\n")
        elif line.startswith("EN "):
            self.enabled = line.endswith("1")
            self._write("OK\n")
        elif line.startswith("MOVE"):
            self._write("OK\n" if self.enabled else "ERR disabled\n")
        elif line.startswith("JOG"):
            pass                                              # jogs are silent, like the firmware
        elif line in ("STOP", "CLOSEALL", "HOME", "ZERO", "ZERO RESET") or line.startswith(("SPEED", "ACCEL", "CLAW", "VALVE")):
            self._write("OK\n")

    def _stat(self):
        while not self._stop.is_set():
            if self.role == "arm":
                self._write(f"STAT en={1 if self.enabled else 0} spd=0.50 pos=1.00,2.00,3.00,4.00,5.00 claw=90 "
                            "lim=0,0,0,0,0 pot=1650,1648 ang=34.2,-3.0,nan ok=1,1\n")
            else:
                self._write("STAT valves=0,0,0\n")
            time.sleep(1.0 / self.stat_hz)

    def received(self, prefix=""):
        with self._lock:
            return [l for l in self.lines if l.startswith(prefix)]

    def close(self):
        self._stop.set()
        for fd in (self.master, self._slave):
            try:
                os.close(fd)
            except OSError:
                pass