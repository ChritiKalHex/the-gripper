#pragma once
// ---------------------------------------------------------------------------
// Serial protocol shared by BOTH ESPs. Plain ASCII, one command per line,
// so you can type it in the PlatformIO monitor and the Viam module can send
// the exact same strings later. No Arduino dependency -> unit-testable.
//
//   ID?                 -> "ID arm" / "ID dispenser"  (find out who's on which port)
//   PING                -> "PONG"   (also resets the dispenser's watchdog)
//   STAT                -> one status line
//
//   --- Arm ESP ---
//   EN <0|1>            enable / disable motor drivers      (Start)
//   STOP                halt all motion                     (B)
//   JOG <axis> <-1..1>  velocity command, expires in 250 ms (sticks / triggers)
//   MOVE <axis> <pos>   go to position in user units        (dashboard presets)
//   SPEED <0..1>        global (master) speed scale         (d-pad up/down)
//   SPEED <axis> <0..1> that axis's own speed trim; multiplies the master (dashboard sliders)
//   ACCEL <axis> <0.05..1>  that axis's acceleration as a fraction of its config.h accel;
//                       refused ("axis moving") while the axis is moving
//   HOME                wrist: home = here, zero = here     (A)
//   ZERO                wrist: zero = here                  (Y)
//   ZERO RESET          wrist: zero back to home            (Y twice)
//   CLAW <deg>          gripper servo angle
//   SETPOS <SH|EL> <mm> "the axis is REALLY at <mm> (home-relative)": fix drift, no motion (pot sync)
//
//   --- Dispenser ESP ---
//   VALVE <n> <0|1>     open/close valve n (0-based)
//   CLOSEALL            close every valve
//
//   axis = SH | EL | BASE | PITCH | ROLL   (or 0..4)
// ---------------------------------------------------------------------------
#include <stddef.h>
#include <stdint.h>

enum AxisId : int { AX_SHOULDER = 0, AX_ELBOW = 1, AX_BASE = 2, AX_PITCH = 3, AX_ROLL = 4, AX_COUNT = 5 };

enum class Cmd : uint8_t {
  None, Id, Ping, Status,
  Enable, Stop, Jog, Move, Speed, Home, Zero, ZeroReset, Claw,
  Valve, CloseAll, SetPos, AxisSpeed, Accel
};

struct Command {
  Cmd type = Cmd::None;
  int axis = -1;            // axis index for JOG/MOVE/AxisSpeed/Accel, valve index for VALVE
  float value = 0;          // velocity / position / speed / angle / 0|1
  const char* err = nullptr;
};

// Parse one line (no newline). Returns false and sets out.err on bad input.
bool parseCommand(const char* line, Command& out);

// Accumulates bytes into lines without blocking.
class LineReader {
 public:
  // Feed one byte; returns true when a complete line is ready in line().
  bool feed(char c) {
    if (c == '\r') return false;
    if (c == '\n') {
      buf_[n_] = '\0';
      const bool ready = (n_ > 0) && !overflow_;
      n_ = 0;
      overflow_ = false;
      return ready;
    }
    if (n_ < sizeof(buf_) - 1) buf_[n_++] = c; else overflow_ = true;
    return false;
  }
  const char* line() const { return buf_; }

 private:
  char buf_[96];
  size_t n_ = 0;
  bool overflow_ = false;
};