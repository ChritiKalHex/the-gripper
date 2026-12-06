#pragma once
// ===========================================================================
// wrist.h - 2-axis bevel-gear differential wrist kinematics (pure math).
//
// Both motors the same way  -> pitch.   Motors opposite ways -> roll.
//   motorA = (pitch + roll) * k        k = steps per joint degree
//   motorB = (pitch - roll) * k        = STEPS_PER_REV * WRIST_RATIO / 360
// The same linear map works for angles->steps and deg/s->steps/s.
// Wrong direction? Flip MOTORS[].invert in config.h, not the math.
// ===========================================================================
#include <math.h>
#include "config.h"

namespace wrist {

inline float k() { return STEPS_PER_REV * WRIST_RATIO / 360.0f; }

inline void jointToMotor(float pitch, float roll, float& a, float& b) {
  if (WRIST_SWAP_PITCH_ROLL) { float t = pitch; pitch = roll; roll = t; }
  a = (pitch + roll) * k();
  b = (pitch - roll) * k();
}

inline void motorToJoint(float a, float b, float& pitch, float& roll) {
  pitch = (a + b) * 0.5f / k();
  roll  = (a - b) * 0.5f / k();
  if (WRIST_SWAP_PITCH_ROLL) { float t = pitch; pitch = roll; roll = t; }
}

// Block rates that would push further past a soft limit.
inline void limitRates(float& pRate, float& rRate, float pitch, float roll) {
  if ((pitch >= PITCH_MAX && pRate > 0) || (pitch <= PITCH_MIN && pRate < 0)) pRate = 0;
  if ((roll  >= ROLL_MAX  && rRate > 0) || (roll  <= ROLL_MIN  && rRate < 0)) rRate = 0;
}

// If either motor would exceed maxSps, scale BOTH so the pitch/roll mix is preserved.
inline void clampPair(float& a, float& b, float maxSps) {
  float m = fmaxf(fabsf(a), fabsf(b));
  if (m > maxSps) { a *= maxSps / m; b *= maxSps / m; }
}

}  // namespace wrist