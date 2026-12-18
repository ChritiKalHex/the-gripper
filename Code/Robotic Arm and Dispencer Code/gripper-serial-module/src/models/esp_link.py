"""
Serial link to ONE ESP32 (the arm or the dispenser).

Pure Python + pyserial. No Viam imports, so it can be unit-tested with a fake ESP.
It owns the serial port, a background thread that:
  * reads lines and keeps the latest STAT telemetry,
  * re-sends "held" jog commands every 100 ms (the firmware drops a jog after 250 ms of silence,
    which is too tight for a network round trip, so THIS is the keepalive),
  * pings the dispenser so its 1 s watchdog never closes a valve mid-pour,
  * reconnects if the USB cable is pulled and replugged.
Safety nets live in the firmware too: if this process dies, jogs expire and valves close on their own.
"""
import collections
import logging
import math
import queue
import threading
import time
from typing import Dict, Optional, Tuple

import serial
from serial.tools import list_ports

BAUD = 115200
JOG_REFRESH_S = 0.10      # re-send a held jog this often
JOG_HOLD_S = 1.0          # stop a held jog if the client hasn't refreshed it for this long
PING_PERIOD_S = 0.30      # dispenser watchdog is 1 s
RECONNECT_S = 2.0
REPLY_TIMEOUT_S = 0.4
BOOT_WAIT_S = 1.0         # opening the port usually reboots an ESP32-S3; give it time before we talk
ID_TIMEOUT_S = 5.0        # keep asking "ID?" for this long (the answer can't come while it's booting)
ID_RETRY_S = 0.5
SILENCE_S = 2.5          # ESP says nothing (arm: STAT at 20 Hz, dispenser: PONG to our pings) this long => link is dead


def open_quiet(path: str, baud: int = BAUD) -> serial.Serial:
    """Open WITHOUT asserting DTR/RTS (on an ESP32-S3 those can reset it into download mode), and
    exclusively, so two modules (or a stray terminal) can't interleave on one port."""
    ser = serial.Serial()
    ser.port, ser.baudrate, ser.timeout = path, baud, 0.05
    ser.exclusive = True
    ser.dtr = False
    ser.rts = False
    ser.open()
    return ser


def identify(ser: serial.Serial, timeout: float = ID_TIMEOUT_S, settle: float = BOOT_WAIT_S,
             stop: Optional[threading.Event] = None) -> Optional[str]:
    """Ask the ESP who it is. Returns 'arm', 'dispenser', ... or None.

    Opening the port tends to reset the board, and a rebooting ESP ignores everything for a second or
    two. So: wait `settle` seconds, then send "ID?" again every ID_RETRY_S until it answers or
    `timeout` runs out. (Asking once, immediately, is what made the first version say 'answered None'.)"""
    def nap(sec: float) -> bool:                            # True = we were told to stop
        if stop is not None:
            return stop.wait(sec)
        time.sleep(sec)
        return False

    if nap(settle):
        return None
    end, buf, next_ask = time.monotonic() + timeout, b"", 0.0
    while time.monotonic() < end:
        now = time.monotonic()
        if now >= next_ask:
            ser.write(b"ID?\n")
            next_ask = now + ID_RETRY_S
        buf += ser.read(max(1, ser.in_waiting))
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            text = line.decode(errors="replace").strip()
            if text.startswith("ID "):
                return text[3:].strip()
        if stop is not None and stop.is_set():
            return None
    return None


def find_port(role: str, baud: int = BAUD, stop: Optional[threading.Event] = None) -> Optional[Tuple[str, serial.Serial]]:
    """Try every USB serial port until one answers 'ID <role>'. Returns (path, open serial) or None."""
    import sys
    for p in list_ports.comports():
        if p.vid is None:                                   # not a USB device
            continue
        if sys.platform == "darwin" and not p.device.startswith("/dev/cu."):
            continue
        try:
            ser = open_quiet(p.device, baud)                # exclusive: skips ports another process holds
        except (serial.SerialException, OSError):
            continue
        try:
            if identify(ser, stop=stop) == role:
                return p.device, ser
        except (serial.SerialException, OSError):
            pass
        ser.close()
    return None


def _num(tok: str):
    try:
        v = float(tok)
    except ValueError:
        return tok
    if math.isnan(v) or math.isinf(v):
        return None                                         # NaN can't travel through Viam's JSON-ish types
    return int(v) if ("." not in tok and v.is_integer()) else v


def parse_stat(line: str) -> Dict[str, object]:
    """'STAT en=1 pos=1,2 ok=1,1' -> {'en': 1, 'pos': [1, 2], 'ok': [1, 1]}"""
    out: Dict[str, object] = {}
    for part in line.split()[1:]:
        if "=" not in part:
            continue
        key, val = part.split("=", 1)
        vals = [_num(x) for x in val.split(",")]
        out[key] = vals[0] if len(vals) == 1 else vals
    return out


class EspLink:
    def __init__(self, role: str, port: Optional[str] = None, logger=None, baud: int = BAUD):
        self.role, self.port, self.baud = role, port, baud
        self.log = logger or logging.getLogger("esp_link")
        self.connected = False
        self.port_in_use: Optional[str] = None
        self.last_error = "not started"
        self.stat: Dict[str, object] = {}
        self.stat_time = 0.0
        self.messages = collections.deque(maxlen=20)        # boot text, '# ...' notes
        self._ser: Optional[serial.Serial] = None
        self._wlock = threading.Lock()                      # serialises writes
        self._req_lock = threading.Lock()                   # one request/reply at a time
        self._stop_count = 0                                # bumped by every stop, so move_all can tell it was stopped
        self._replies: "queue.Queue[str]" = queue.Queue()
        self._jog_lock = threading.Lock()
        self._jogs: Dict[str, Tuple[float, float, float]] = {}   # axis -> (value, last_client_update, last_sent)
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._last_ping = 0.0

    # ------------------------------------------------------------------ lifecycle
    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name=f"esp-link-{self.role}", daemon=True)
        self._thread.start()

    def shutdown(self) -> None:
        """Put the hardware in a safe state, then close the port."""
        self._safe_state()
        with self._wlock:
            if self._ser is not None:
                try:
                    self._ser.flush()
                except (serial.SerialException, OSError):
                    pass
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.5)
        with self._wlock:
            if self._ser is not None:
                try:
                    self._ser.close()
                except (serial.SerialException, OSError):
                    pass
                self._ser = None
        self.connected = False

    # ------------------------------------------------------------------ commands
    def request(self, line: str, timeout: float = REPLY_TIMEOUT_S) -> Tuple[str, str]:
        """Send a command and wait for the ESP's OK / ERR. Returns (status, text);
        status is OK, ERR, TIMEOUT or DISCONNECTED."""
        with self._req_lock:
            return self._request_locked(line, timeout)

    def _request_locked(self, line: str, timeout: float = REPLY_TIMEOUT_S) -> Tuple[str, str]:
        if not self.connected:
            return "DISCONNECTED", self.last_error or "not connected"
        while True:                                         # drop stale replies
            try:
                self._replies.get_nowait()
            except queue.Empty:
                break
        if not self._send(line):
            return "DISCONNECTED", self.last_error
        try:
            reply = self._replies.get(timeout=timeout)
        except queue.Empty:
            return "TIMEOUT", "no reply from ESP"
        if reply == "OK":
            return "OK", ""
        return "ERR", reply[3:].strip() or "error"

    def move_all(self, targets: Dict[str, float]) -> Tuple[str, str]:
        """Start several MOVEs as one unit. A STOP that arrives partway wins: the remaining MOVEs are never
        sent, and the STOP goes out after the ones that were. If any MOVE fails, the others are stopped."""
        before = self._stop_count
        with self._req_lock:
            for axis, value in targets.items():
                if self._stop_count != before:
                    return "ERR", "stopped"
                res = self._request_locked(f"MOVE {axis} {value:.3f}")
                if res[0] != "OK":
                    self._request_locked("STOP")
                    return res[0], f"{axis}: {res[1]}"
        return "OK", ""

    def set_jog(self, axis: str, value: float) -> None:
        """value != 0 starts/refreshes a held jog; 0 stops it immediately."""
        now = time.monotonic()
        if value == 0:
            with self._jog_lock:
                self._jogs.pop(axis, None)
            self._send(f"JOG {axis} 0")
            return
        with self._jog_lock:
            self._jogs[axis] = (value, now, now)
        self._send(f"JOG {axis} {value:.2f}")

    def stop_all(self) -> Tuple[str, str]:
        self._stop_count += 1                               # before waiting for the lock: cuts a move_all short
        with self._jog_lock:
            self._jogs.clear()
        return self.request("STOP" if self.role == "arm" else "CLOSEALL")

    def status(self) -> Dict[str, object]:
        age = round(time.monotonic() - self.stat_time, 2) if self.stat_time else None
        return {
            "role": self.role, "connected": self.connected, "port": self.port_in_use,
            "last_error": self.last_error, "stat_age_s": age,
            "stat": dict(self.stat), "messages": list(self.messages)[-5:],
        }

    # ------------------------------------------------------------------ internals
    def _safe_state(self) -> None:
        with self._jog_lock:
            self._jogs.clear()
        self._send("STOP" if self.role == "arm" else "CLOSEALL")

    def _send(self, line: str) -> bool:
        with self._wlock:
            if self._ser is None:
                return False
            try:
                self._ser.write((line + "\n").encode())
                return True
            except (serial.SerialException, OSError) as e:
                self.last_error = f"write failed: {e}"
                return False

    def _run(self) -> None:
        while not self._stop.is_set():
            if self._connect():
                try:
                    self._serve()
                except (serial.SerialException, OSError) as e:
                    self.last_error = f"serial error: {e}"
                except Exception as e:                      # a bug must never leave a dead thread + "connected: true"
                    self.last_error = f"internal error: {type(e).__name__}: {e}"
                    self.log.exception("%s ESP link crashed, reconnecting", self.role)
                self._drop()
            if not self._stop.is_set():
                self._stop.wait(RECONNECT_S)

    def _connect(self) -> bool:
        try:
            if self.port:
                ser = open_quiet(self.port, self.baud)
                found = identify(ser, stop=self._stop)
                if found != self.role:
                    ser.close()
                    if found is None:
                        self.last_error = (f"{self.port}: no answer to 'ID?' after {ID_TIMEOUT_S:.0f} s "
                                           "(board in download mode, crash-looping, or running other firmware?)")
                    else:
                        self.last_error = f"{self.port} answered {found!r}, expected {self.role!r}"
                    return False
                path = self.port
            else:
                res = find_port(self.role, self.baud, stop=self._stop)
                if res is None:
                    self.last_error = f"no USB serial port answered 'ID {self.role}'"
                    return False
                path, ser = res
        except (serial.SerialException, OSError) as e:
            self.last_error = f"cannot open serial port: {e}"
            return False
        with self._wlock:
            self._ser = ser
        self.port_in_use, self.connected, self.last_error = path, True, ""
        self.log.info("connected to %s ESP on %s", self.role, path)
        return True

    def _drop(self) -> None:
        self.connected = False
        with self._wlock:
            if self._ser is not None:
                try:
                    self._ser.close()
                except (serial.SerialException, OSError):
                    pass
                self._ser = None
        if not self._stop.is_set():                         # a deliberate shutdown isn't a warning
            self.log.warning("%s ESP disconnected: %s", self.role, self.last_error or "link closed")

    def _serve(self) -> None:
        ser, buf = self._ser, b""
        last_rx = time.monotonic()
        while not self._stop.is_set():
            chunk = ser.read(max(1, ser.in_waiting))        # blocks <= 50 ms
            if chunk:
                last_rx = time.monotonic()
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    self._on_line(line.decode(errors="replace").strip())
            elif time.monotonic() - last_rx > SILENCE_S:
                # The port is open but the ESP has gone quiet (hung, held in reset, brown-out...). Dropping the link makes
                # _run reopen the port, which also resets the board and re-checks who is on it.
                raise serial.SerialException(f"no data from the ESP for {SILENCE_S:.1f} s")
            self._tick()

    def _on_line(self, line: str) -> None:
        if not line:
            return
        if line.startswith("STAT"):
            self.stat, self.stat_time = parse_stat(line), time.monotonic()
        elif line == "OK" or line.startswith("ERR"):
            self._replies.put(line)
        elif line == "PONG" or line.startswith("ID "):
            pass
        else:
            self.messages.append(line)

    def _tick(self) -> None:
        now = time.monotonic()
        if self.role == "dispenser" and now - self._last_ping >= PING_PERIOD_S:
            self._last_ping = now
            self._send("PING")
        with self._jog_lock:
            items = list(self._jogs.items())
        for axis, (value, stamp, last_sent) in items:
            if now - stamp > JOG_HOLD_S:                    # client went quiet: stop that axis
                with self._jog_lock:
                    self._jogs.pop(axis, None)
                self._send(f"JOG {axis} 0")
            elif now - last_sent >= JOG_REFRESH_S:
                self._send(f"JOG {axis} {value:.2f}")
                with self._jog_lock:
                    if axis in self._jogs:
                        self._jogs[axis] = (value, stamp, now)