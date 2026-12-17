#include "Protocol.h"
#include <stdlib.h>
#include <string.h>

namespace {

// case-insensitive equality (avoids strcasecmp portability issues)
bool ieq(const char* a, const char* b) {
  while (*a && *b) {
    char x = *a, y = *b;
    if (x >= 'a' && x <= 'z') x -= 32;
    if (y >= 'a' && y <= 'z') y -= 32;
    if (x != y) return false;
    ++a; ++b;
  }
  return *a == *b;
}

bool parseFloat(const char* s, float& out) {
  if (!s) return false;
  char* end = nullptr;
  const float v = strtof(s, &end);
  if (end == s || *end != '\0') return false;
  if (v != v || v > 1e9f || v < -1e9f) return false;  // NaN / absurd
  out = v;
  return true;
}

bool parseInt(const char* s, int& out) {
  if (!s) return false;
  char* end = nullptr;
  const long v = strtol(s, &end, 10);
  if (end == s || *end != '\0') return false;
  out = (int)v;
  return true;
}

int axisFromToken(const char* t) {
  if (!t) return -1;
  if (ieq(t, "SH")    || ieq(t, "SHOULDER") || ieq(t, "0")) return AX_SHOULDER;
  if (ieq(t, "EL")    || ieq(t, "ELBOW")    || ieq(t, "1")) return AX_ELBOW;
  if (ieq(t, "BASE")  || ieq(t, "2"))                       return AX_BASE;
  if (ieq(t, "PITCH") || ieq(t, "3"))                       return AX_PITCH;
  if (ieq(t, "ROLL")  || ieq(t, "4"))                       return AX_ROLL;
  return -1;
}

}  // namespace

bool parseCommand(const char* line, Command& out) {
  out = Command();
  char buf[96];
  const size_t n = strlen(line);
  if (n >= sizeof(buf)) { out.err = "line too long"; return false; }
  memcpy(buf, line, n + 1);

  char* save = nullptr;
  char* verb = strtok_r(buf, " \t", &save);
  if (!verb) { out.err = "empty"; return false; }
  char* a1 = strtok_r(nullptr, " \t", &save);
  char* a2 = strtok_r(nullptr, " \t", &save);
  if (strtok_r(nullptr, " \t", &save)) { out.err = "too many args"; return false; }

  // helpers: each returns true on success, otherwise sets out.err
  auto noArgs = [&]() { if (a1) { out.err = "no args expected"; return false; } return true; };

  if (ieq(verb, "ID?"))      { out.type = Cmd::Id;     return noArgs(); }
  if (ieq(verb, "PING"))     { out.type = Cmd::Ping;   return noArgs(); }
  if (ieq(verb, "STAT"))     { out.type = Cmd::Status; return noArgs(); }
  if (ieq(verb, "STOP"))     { out.type = Cmd::Stop;   return noArgs(); }
  if (ieq(verb, "HOME"))     { out.type = Cmd::Home;   return noArgs(); }
  if (ieq(verb, "CLOSEALL")) { out.type = Cmd::CloseAll; return noArgs(); }

  if (ieq(verb, "ZERO")) {
    if (!a1) { out.type = Cmd::Zero; return true; }
    if (ieq(a1, "RESET") && !a2) { out.type = Cmd::ZeroReset; return true; }
    out.err = "usage: ZERO | ZERO RESET";
    return false;
  }

  if (ieq(verb, "EN")) {
    int v;
    if (a2 || !parseInt(a1, v) || (v != 0 && v != 1)) { out.err = "usage: EN <0|1>"; return false; }
    out.type = Cmd::Enable; out.value = (float)v;
    return true;
  }

  if (ieq(verb, "CLAW")) {
    float v;
    if (a2 || !parseFloat(a1, v)) { out.err = "usage: CLAW <deg>"; return false; }
    out.type = Cmd::Claw;
    out.value = v;
    return true;
  }

  if (ieq(verb, "SPEED")) {
    float v;
    if (!a2) {                                   // SPEED <0..1>: the master scale
      if (!parseFloat(a1, v)) { out.err = "usage: SPEED <0..1> | SPEED <axis> <0..1>"; return false; }
      out.type = Cmd::Speed;
      out.value = v;
      return true;
    }
    const int ax = axisFromToken(a1);            // SPEED <axis> <0..1>: that axis's own trim
    if (ax < 0) { out.err = "bad axis (SH EL BASE PITCH ROLL)"; return false; }
    if (!parseFloat(a2, v)) { out.err = "bad number"; return false; }
    out.type = Cmd::AxisSpeed; out.axis = ax; out.value = v;
    return true;
  }

  if (ieq(verb, "ACCEL")) {
    float v;
    const int ax = axisFromToken(a1);
    if (ax < 0) { out.err = "bad axis (SH EL BASE PITCH ROLL)"; return false; }
    if (!parseFloat(a2, v)) { out.err = "usage: ACCEL <axis> <0.05..1>"; return false; }
    out.type = Cmd::Accel; out.axis = ax; out.value = v;
    return true;
  }

  if (ieq(verb, "JOG") || ieq(verb, "MOVE")) {
    float v;
    const int ax = axisFromToken(a1);
    if (ax < 0) { out.err = "bad axis (SH EL BASE PITCH ROLL)"; return false; }
    if (!parseFloat(a2, v)) { out.err = "bad number"; return false; }
    out.type = ieq(verb, "JOG") ? Cmd::Jog : Cmd::Move;
    out.axis = ax;
    out.value = v;
    return true;
  }

  if (ieq(verb, "SETPOS")) {
    float v;
    const int ax = axisFromToken(a1);
    if (ax != AX_SHOULDER && ax != AX_ELBOW) { out.err = "SETPOS only for SH or EL"; return false; }
    if (!parseFloat(a2, v)) { out.err = "bad number"; return false; }
    out.type = Cmd::SetPos; out.axis = ax; out.value = v;
    return true;
  }

  if (ieq(verb, "VALVE")) {
    int idx, st;
    if (!parseInt(a1, idx) || idx < 0 || !parseInt(a2, st) || (st != 0 && st != 1)) {
      out.err = "usage: VALVE <n> <0|1>";
      return false;
    }
    out.type = Cmd::Valve; out.axis = idx; out.value = (float)st;
    return true;
  }

  out.err = "unknown command";
  return false;
}