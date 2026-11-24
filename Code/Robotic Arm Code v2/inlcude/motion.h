#pragma once
// ===========================================================================
// motion.h - step generation + velocity/position planning. Pure C++ (no Arduino),
// so the exact code that runs on the ESP32 is also unit-tested on a PC.
//
//  StepGen : runs in a 20 kHz timer ISR. Phase accumulator ("DDS"): every tick adds
//            `inc` to a 32-bit counter, each overflow = one STEP pulse. That gives
//            smooth, jitter-free pulse rates for all 5 motors from ONE timer.
//  Axis    : runs in loop() at ~1 kHz. Slews actual velocity toward what the
//            controller wants (accel limit), or toward a target position.
// ===========================================================================
#include <math.h>
#include <stdint.h>
#include "config.h"

// Forced inline so tick() is compiled INTO the interrupt handler itself instead of being
// a separate function that might live in flash. Defensive habit: code in flash can't run
// while flash is being written (e.g. Bluetooth pairing saves keys), which at best delays
// steps and at worst crashes if the interrupt is configured IRAM-safe.
#define ISR_INLINE inline __attribute__((always_inline))

namespace mot {

constexpr uint32_t TICK_HZ = 20000;       // ISR rate. Max step rate = TICK_HZ/2.
constexpr uint8_t  DIR_HOLD_TICKS = 2;    // pause after a DIR change (>= 100 us setup)

enum : uint8_t { EV_STEP_HI = 1, EV_STEP_LO = 2, EV_DIR = 4 };

struct StepGen {
  // written by loop(), read by the ISR
  volatile uint32_t inc = 0;
  volatile int8_t   dirSign = 1;      // logical direction (+1 / -1)
  volatile bool     useTarget = false;
  volatile int32_t  target = 0;
  // owned by the ISR
  volatile int32_t  pos = 0;          // logical step count
  uint32_t acc = 0;
  int8_t   applied = 0;
  uint8_t  hold = 0;
  bool     high = false;
  bool     pending = false;

  // One ISR tick. Returns EV_* flags telling the caller which pins to write.
  ISR_INLINE uint8_t tick() {
    uint8_t ev = 0;
    bool lowered = false;
    if (high) { high = false; lowered = true; ev |= EV_STEP_LO; }  // pulse = exactly 1 tick
    int8_t d = dirSign;
    if (d != applied) { applied = d; hold = DIR_HOLD_TICKS; ev |= EV_DIR; }
    if (hold) { hold--; return ev; }
    uint32_t i = inc;
    if (!i) { pending = false; return ev; }
    if (useTarget && pos == target) { pending = false; return ev; }  // arrived: stop on the exact step
    uint32_t prev = acc;
    acc += i;                                   // accumulate EVERY tick, even the one that ends a pulse
    if (acc < prev || pending) {                // overflow = one step due
      if (lowered) {
        pending = true;                         // can't raise STEP in the tick that lowers it; do it next tick
      } else {
        pending = false; high = true; pos += d; ev |= EV_STEP_HI;
      }
    }
    return ev;
  }
};

enum Mode : uint8_t { IDLE, JOG, MOVE };

struct Axis {
  StepGen gen;
  Mode    mode = IDLE;
  float   v = 0;          // current velocity, steps/s (signed)
  float   vCmd = 0;       // JOG: requested velocity
  float   accel = ACCEL;  // steps/s^2
  float   cruise = DEFAULT_CRUISE;   // MOVE: top speed
  int32_t tgt = 0;        // MOVE: target position
  bool    done = false;   // set when a MOVE finishes; caller clears it
};

inline float wantVel(const Axis& a) {
  if (a.mode == JOG) return a.vCmd;
  if (a.mode == MOVE) {
    float dist = fabsf((float)(a.tgt - a.gen.pos));
    // fastest speed from which we can still brake to a stop at the target
    float vm = sqrtf(2.0f * a.accel * dist);
    if (vm > a.cruise) vm = a.cruise;
    float floorV = START_SPEED < a.cruise ? START_SPEED : a.cruise;
    if (vm < floorV) vm = floorV;
    return (a.tgt > a.gen.pos) ? vm : -vm;
  }
  return 0.0f;
}

inline void apply(Axis& a) {
  if (a.v > 0) a.gen.dirSign = 1; else if (a.v < 0) a.gen.dirSign = -1;
  a.gen.target = a.tgt;
  a.gen.useTarget = (a.mode == MOVE);
  a.gen.inc = (uint32_t)((double)fabsf(a.v) * (4294967296.0 / (double)TICK_HZ));
}

inline void hardStop(Axis& a) {
  a.v = 0; a.vCmd = 0; a.mode = IDLE;
  a.gen.inc = 0; a.gen.useTarget = false;
}

// Advance a group of axes by dt seconds. Axes in one group are slewed together so
// they reach their new velocities at the same instant - this is what keeps a
// differential wrist moving along the direction you asked for during ramps.
inline void updateGroup(Axis** g, int n, float dt) {
  float want[4];
  float tmax = 0;
  for (int k = 0; k < n; k++) {
    Axis& a = *g[k];
    if (a.mode == MOVE && a.gen.pos == a.tgt) {      // arrived
      a.v = 0; a.mode = IDLE; a.done = true;
    }
    want[k] = wantVel(a);
    float t = fabsf(want[k] - a.v) / a.accel;
    if (t > tmax) tmax = t;
  }
  float frac = (tmax <= dt) ? 1.0f : dt / tmax;
  for (int k = 0; k < n; k++) {
    Axis& a = *g[k];
    a.v += (want[k] - a.v) * frac;
    if (a.v > SPEED_LIMIT) a.v = SPEED_LIMIT;
    if (a.v < -SPEED_LIMIT) a.v = -SPEED_LIMIT;
    apply(a);
  }
}

// Relative move of `steps` at `cruiseSps` with `accelSps2`.
inline void moveBy(Axis& a, int32_t steps, float cruiseSps, float accelSps2) {
  a.tgt = a.gen.pos + steps;
  a.cruise = cruiseSps;
  a.accel = accelSps2;
  a.mode = MOVE;
  a.done = false;
}

inline void forceJog(Axis& a, float vSps) { a.mode = JOG; a.vCmd = vSps; a.accel = ACCEL; }

// JOG at a signed velocity (steps/s). A zero request does not cancel a MOVE.
inline bool jog(Axis& a, float vSps) {
  if (vSps == 0.0f && a.mode != JOG) return false;
  forceJog(a, vSps);
  return true;
}

// Ramp to a stop. If the axis is already IDLE, this does nothing.
inline void softStop(Axis& a) { if (a.mode != IDLE) forceJog(a, 0.0f); }

}  // namespace motion