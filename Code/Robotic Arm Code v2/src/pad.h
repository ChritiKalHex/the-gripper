#pragma once
// ===========================================================================
// pad.h - the ONE controller representation shared by both input paths.
//   Bluepad32 (wireless)  ->  Pad  <-  serial "g ..." frames from the PC SDL3 app
// Convention for both: sticks -1..1 with UP = negative (what SDL and Bluepad32 report),
// triggers 0..1.
// ===========================================================================
#include <math.h>
#include <stdint.h>

enum : uint16_t {
  BTN_A = 1 << 0,  BTN_B = 1 << 1,  BTN_X = 1 << 2,  BTN_Y = 1 << 3,
  BTN_LB = 1 << 4, BTN_RB = 1 << 5,
  BTN_DUP = 1 << 6, BTN_DDOWN = 1 << 7, BTN_DLEFT = 1 << 8, BTN_DRIGHT = 1 << 9,
  BTN_START = 1 << 10, BTN_BACK = 1 << 11,
};

struct Pad {
  float lx = 0, ly = 0, rx = 0, ry = 0;   // sticks
  float lt = 0, rt = 0;                   // triggers
  uint16_t btn = 0;
};

// deadzone + expo curve: small stick motion -> slow, fine control
inline float shapeAxis(float v, float dz, float expo) {
  float a = fabsf(v);
  if (a < dz) return 0.0f;
  a = (a - dz) / (1.0f - dz);
  if (a > 1.0f) a = 1.0f;
  a = powf(a, expo);
  return v < 0 ? -a : a;
}