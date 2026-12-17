"""
Turns a dashboard / do_command dict into ESP commands. No Viam or serial imports: unit-testable.

ARM        {"command": "enable", "value": true}      {"command": "stop"}
           {"command": "toggle_enable"}    (flips what the ESP reports; no fresh telemetry = disable)
           {"command": "jog",  "axis": "SH", "value": 0.5}     (-1..1; 0 stops; keeps going until stopped
                                                                or the client goes quiet for 1 s)
           {"command": "move", "axis": "EL", "value": 20}      (user units: mm for SH/EL, degrees otherwise)
           {"command": "move_all", "targets": {"SH": 5, "EL": -3, "BASE": 20}}   several axes at once; STOP cancels all
           {"command": "speed", "value": 0.5}   (master scale for every axis; the D-pad moves this one)
           {"command": "speed", "axis": "EL", "value": 0.4}   (that axis's own trim, 0..1; multiplies the master)
           {"command": "accel", "axis": "EL", "value": 0.5}   (that axis's acceleration, 0.05..1 of its config.h accel;
                                                                refused with "axis moving" while that axis is moving)
           {"command": "claw", "deg": 90}
           {"command": "claw_step", "delta": -2}    (move the claw relative to where it is now)
           {"command": "home"}  {"command": "zero"}  {"command": "zero_reset"}
           POT SKELETON (joint = "SH" | "EL"; see potcal.py):
           {"command": "pot_capture", "joint": "SH", "deg": 30.0, "mm": 85.0}   hold still! averages ~1 s of pot readings
           {"command": "pot_status"}   {"command": "pot_clear", "joint": "SH"}   {"command": "pot_snippet"}
           {"command": "pot_sync", "joint": "SH"|"EL"|"all", "max_delta_mm": 10, "force": false, "dry_run": false}
DISPENSER  {"command": "valve", "index": 0, "open": true}  or  {"drink": "cola", "open": true}
           {"command": "close_all"}
BOTH       {"command": "status"}   {"command": "id"}   {"command": "ping"}
           {"command": "raw", "line": "..."}   (only if the resource has allow_raw: true)
Axes: SH, EL, BASE, PITCH, ROLL.
"""
import math
import time
from typing import Any, Dict, Mapping, Sequence

AXES = {"SH": "SH", "SHOULDER": "SH", "EL": "EL", "ELBOW": "EL",
        "BASE": "BASE", "PITCH": "PITCH", "ROLL": "ROLL"}

CLAW_CACHE_S = 0.5        # trust our own last claw target this long (telemetry lags a command slightly)
CLAW_CACHE_DEG = 10       # ...but only while it agrees with the ESP to within this


def _float(cmd: Mapping[str, Any], key: str, lo: float = None, hi: float = None) -> float:
    if key not in cmd:
        raise ValueError(f"missing '{key}'")
    try:
        v = float(cmd[key])
    except (TypeError, ValueError):
        raise ValueError(f"'{key}' must be a number")
    if math.isnan(v) or math.isinf(v):
        raise ValueError(f"'{key}' must be a finite number")
    if lo is not None and v < lo or hi is not None and v > hi:
        raise ValueError(f"'{key}' must be between {lo} and {hi}")
    return v


def _axis(cmd: Mapping[str, Any]) -> str:
    name = str(cmd.get("axis", "")).upper()
    if name not in AXES:
        raise ValueError("'axis' must be one of SH, EL, BASE, PITCH, ROLL")
    return AXES[name]


def _outcome(res) -> Dict[str, Any]:
    status, text = res
    return {"ok": True} if status == "OK" else {"ok": False, "error": text or status.lower()}


def handle(link, role: str, command: Mapping[str, Any], *, num_valves: int = 3,
           allow_raw: bool = False, drinks: Sequence[str] = (), cal=None,
           sample_s: float = 1.0) -> Dict[str, Any]:
    try:
        return _handle(link, role, dict(command), num_valves, allow_raw, list(drinks), cal, sample_s)
    except ValueError as e:
        return {"ok": False, "error": str(e)}


def _handle(link, role, cmd, num_valves, allow_raw, drinks, cal=None, sample_s=1.0) -> Dict[str, Any]:
    name = str(cmd.get("command", "")).lower()

    # ---- both roles ----
    if name == "status":
        s = link.status()
        s["drinks"] = drinks
        return {"ok": True, "status": s}
    if name == "id":
        return {"ok": link.connected, "id": role}
    if name == "ping":
        return {"ok": link.connected}
    if name == "raw":
        if not allow_raw:
            return {"ok": False, "error": "raw commands are disabled (set allow_raw: true)"}
        line = str(cmd.get("line", "")).strip()
        if not line:
            raise ValueError("missing 'line'")
        return _outcome(link.request(line))

    # ---- dispenser ----
    if role == "dispenser":
        if name == "valve":
            if "drink" in cmd:
                names = [str(d).lower() for d in drinks]
                if str(cmd["drink"]).lower() not in names:
                    raise ValueError(f"unknown drink {cmd['drink']!r}; known: {drinks}")
                idx = names.index(str(cmd["drink"]).lower())
            else:
                idx_f = _float(cmd, "index", 0, num_valves - 1)
                if not idx_f.is_integer():
                    raise ValueError("'index' must be a whole number")
                idx = int(idx_f)
            return _outcome(link.request(f"VALVE {idx} {1 if cmd.get('open') else 0}"))
        if name == "close_all":
            return _outcome(link.request("CLOSEALL"))
        return {"ok": False, "error": f"unknown dispenser command {name!r}"}

    # ---- arm ----
    if name.startswith("pot_"):
        return _pot(link, name, cmd, cal, sample_s)
    if name == "enable":
        return _outcome(link.request(f"EN {1 if cmd.get('value') else 0}"))
    if name == "toggle_enable":
        return _toggle_enable(link)
    if name == "stop":
        return _outcome(link.stop_all())
    if name == "jog":
        axis, value = _axis(cmd), _float(cmd, "value", -1, 1)
        link.set_jog(axis, value)
        out: Dict[str, Any] = {"ok": True}
        if link.stat.get("en") == 0:
            out["warning"] = "drivers are disabled; send {'command': 'enable', 'value': true}"
        return out
    if name == "move":
        axis, value = _axis(cmd), _float(cmd, "value")
        return _outcome(link.request(f"MOVE {axis} {value:.3f}"))
    if name == "move_all":
        targets = cmd.get("targets")
        if not isinstance(targets, Mapping) or not targets:
            raise ValueError("'targets' must be like {\"SH\": 5, \"EL\": -3}")
        return _outcome(link.move_all({_axis({"axis": a}): _float(targets, a) for a in targets}))
    if name == "speed":
        value = _float(cmd, "value", 0, 1)
        if "axis" in cmd:                       # one motor's own trim
            return _outcome(link.request(f"SPEED {_axis(cmd)} {value:.2f}"))
        return _outcome(link.request(f"SPEED {value:.2f}"))
    if name == "accel":
        axis, value = _axis(cmd), _float(cmd, "value", 0.05, 1)
        return _outcome(link.request(f"ACCEL {axis} {value:.2f}"))
    if name == "claw":
        return _claw(link, _float(cmd, "deg", 0, 180))
    if name == "claw_step":
        delta = _float(cmd, "delta", -180, 180)
        current = float(_fresh_stat(link)["claw"])
        cached = getattr(link, "claw_target", None)
        if (cached is not None and time.monotonic() - link.claw_time < CLAW_CACHE_S
                and abs(cached - current) <= CLAW_CACHE_DEG):
            current = cached
        return _claw(link, max(0.0, min(180.0, current + delta)))
    if name in ("home", "zero"):
        return _outcome(link.request(name.upper()))
    if name == "zero_reset":
        return _outcome(link.request("ZERO RESET"))
    return {"ok": False, "error": f"unknown arm command {name!r}"}


def _claw(link, deg: float) -> Dict[str, Any]:
    out = _outcome(link.request(f"CLAW {deg:.0f}"))
    if out["ok"]:
        link.claw_target, link.claw_time = round(deg), time.monotonic()
    return out


def _toggle_enable(link) -> Dict[str, Any]:
    # Fail safe: only ENABLE when we can actually see that the drivers are disabled right now.
    try:
        enable = _fresh_stat(link).get("en") == 0
    except ValueError:
        enable = False
    out = _outcome(link.request(f"EN {1 if enable else 0}"))
    out["enabled_requested"] = enable
    return out


# ---------------------------------------------------------------------------------------------- pots (skeleton)
def _joint(cmd) -> str:
    j = str(cmd.get("joint", "")).upper()
    j = {"SHOULDER": "SH", "ELBOW": "EL"}.get(j, j)
    if j not in ("SH", "EL"):
        raise ValueError("'joint' must be SH or EL")
    return j


def _fresh_stat(link, max_age: float = 0.5):
    st = link.status()
    age = st.get("stat_age_s")
    if not link.connected or age is None or age > max_age:
        raise ValueError("no fresh telemetry from the arm ESP (is it connected?)")
    return st["stat"]


def _pot(link, name, cmd, cal, sample_s) -> Dict[str, Any]:
    if cal is None:
        return {"ok": False, "error": "pot calibration is not available on this resource"}
    idx = {"SH": 0, "EL": 1}

    if name == "pot_status":
        out: Dict[str, Any] = {"ok": True, "calibration": cal.summary(), "live": {}}
        try:
            stat = _fresh_stat(link)
            for j, i in idx.items():
                mv = stat["pot"][i]
                out["live"][j] = {"mv": mv, "deg": cal.deg_from_mv(j, mv), "pot_ok": stat["ok"][i] == 1,
                                  "firmware_deg": stat["ang"][i], "pos_mm": stat["pos"][i]}
        except (ValueError, KeyError, IndexError, TypeError) as e:
            out["live_error"] = str(e)
        return out
    if name == "pot_snippet":
        return {"ok": True, "config_h": cal.snippet()}
    if name == "pot_clear":
        cal.clear(_joint(cmd))
        return {"ok": True}

    if name == "pot_capture":
        j, i = _joint(cmd), idx[_joint(cmd)]
        deg = _float(cmd, "deg", -360, 360)
        mm = _float(cmd, "mm", 0, 1000) if "mm" in cmd else None
        samples = []
        end = time.monotonic() + sample_s
        while True:
            stat = _fresh_stat(link)
            if stat["ok"][i] != 1:
                return {"ok": False, "error": f"{j} pot reads at/near a rail (ok=0): wiring or range problem"}
            samples.append(float(stat["pot"][i]))
            if time.monotonic() >= end:
                break
            time.sleep(0.05)
        spread = max(samples) - min(samples)
        if spread > 25:
            return {"ok": False, "error": f"{j} pot moved {spread:.0f} mV during capture: hold the joint still"}
        mv = sum(samples) / len(samples)
        n = cal.add(j, mv, deg, mm)
        return {"ok": True, "joint": j, "mv": round(mv, 1), "points": n,
                "note": "need >= 2 points per joint, spread across the range" if n < 2 else "fit updated"}

    if name == "pot_sync":
        which = str(cmd.get("joint", "all")).upper()
        joints = ["SH", "EL"] if which == "ALL" else [_joint(cmd)]
        max_delta = _float(cmd, "max_delta_mm", 0, 500) if "max_delta_mm" in cmd else 10.0
        force, dry = bool(cmd.get("force", False)), bool(cmd.get("dry_run", False))
        stat = _fresh_stat(link)
        results, ok_all = {}, True
        for j in joints:
            i = idx[j]
            r: Dict[str, Any] = {}
            deg = cal.deg_from_mv(j, stat["pot"][i]) if stat["ok"][i] == 1 else None
            if stat["ok"][i] != 1:
                r["error"] = "pot reads at/near a rail"
            elif deg is None:
                r["error"] = "pot not calibrated (need >= 2 pot_capture points)"
            else:
                target = cal.mm_from_deg(j, deg)
                if target is None:
                    r["error"] = f"angle {deg:.1f} deg is outside the calibrated poses (or fewer than 2 poses have 'mm')"
                else:
                    was = stat["pos"][i]
                    r.update(angle_deg=round(deg, 2), target_mm=round(target, 2), was_mm=was, delta_mm=round(target - was, 2))
                    if abs(target - was) > max_delta and not force:
                        r["error"] = f"correction {target - was:.1f} mm exceeds max_delta_mm={max_delta}; check calibration or pass force"
                    elif not dry:
                        status, text = link.request(f"SETPOS {j} {target:.3f}")
                        if status != "OK":
                            r["error"] = text or status.lower()
                    r["applied"] = "error" not in r and not dry
            ok_all &= "error" not in r
            results[j] = r
        return {"ok": ok_all, "results": results}

    return {"ok": False, "error": f"unknown pot command {name!r}"}