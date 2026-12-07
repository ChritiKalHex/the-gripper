#pragma once
// ===========================================================================
// config.h - every number you might want to change lives here.
// Pure constants, no Arduino includes (so the logic can be unit-tested on a PC).
// ===========================================================================
#include <stdint.h>

#define USE_BLUEPAD32 1      // 0 = serial-only build (use with the PC SDL3 bridge)

// ---- Motors ---------------------------------------------------------------
// Index order matters everywhere: serial commands are 1-based (m1..m5).
enum MotorId : uint8_t {
  M_ACT1 = 0, M_ACT2 = 1,      // actuators  (triggers)
  M_BASE = 2,                  // base       (right stick X)
  M_WRIST_A = 3, M_WRIST_B = 4,// differential wrist (left stick)
  NUM_MOTORS = 5
};

struct MotorCfg { uint8_t pls, dir, coff, oheat; bool invert; };

// COFF: LOW = current on, HIGH = shaft free.  OHEAT: reads LOW when overheated.
// Moved vs your original: M1 OHEAT 0->1 (GPIO0 is a boot strap), M5 18..21 -> 38..41
// (GPIO19/20 are the S3's native-USB pins; 38-41 are free on an N16R8 board).
static const MotorCfg MOTORS[NUM_MOTORS] = {
  //  PLS DIR COFF OHEAT invert
  {   2,  3,  4,  1, false },  // M1 actuator 1
  {   6,  7,  8,  9, true  },  // M2 actuator 2
  {  10, 11, 12, 13, false },  // M3 base
  {  14, 15, 16, 17, false },  // M4 wrist A
  {  38, 39, 40, 41, false },  // M5 wrist B
};

// ---- Stepping (same meaning as your original sketch) ----------------------
constexpr float STEPS_PER_REV  = 400.0f;    // pulses per motor rev (driver setting)
constexpr float START_SPEED    = 200.0f;    // steps/s the motor can start/stop from
constexpr float SPEED_LIMIT    = 8000.0f;   // hard cap, steps/s
constexpr float DEFAULT_CRUISE = 2000.0f;   // steps/s, changed at runtime by "v"
constexpr float ACCEL          = 10000.0f;  // steps/s^2 (~ your RAMP_STEPS=200 ramp to 2000)

// ---- Differential wrist ---------------------------------------------------
// Motor pinion -> side bevel ratio. 53/11 is from your README (the NEMA23 build);
// set to 1.0 for direct drive or your real ratio.
constexpr float WRIST_RATIO = 53.0f / 11.0f;
constexpr bool  WRIST_SWAP_PITCH_ROLL = false;  // swap if the stick axes feel swapped
constexpr float PITCH_MIN = -70, PITCH_MAX = 70;  // soft joint limits, degrees
constexpr float ROLL_MIN  = -90, ROLL_MAX  = 90;  // (guesses - tighten to your build)
constexpr float WRIST_MAX_DPS  = 90.0f;     // joint deg/s at full stick, speed level 1.0
constexpr float WRIST_MOVE_DPS = 60.0f;     // joint deg/s for A-button "go home"

// ---- Input feel -----------------------------------------------------------
constexpr float STICK_DEADZONE = 0.12f, STICK_EXPO = 2.0f;
constexpr float TRIG_DEADZONE  = 0.05f, TRIG_EXPO  = 1.5f;
constexpr bool  INVERT_PITCH_STICK = true;   // stick up = pitch +
constexpr bool  INVERT_ROLL_STICK  = false;
constexpr bool  INVERT_BASE_STICK  = false;
constexpr uint32_t PAD_TIMEOUT_MS  = 300;    // no controller data this long -> stop
static const float SPEED_LEVELS[] = { 0.1f, 0.2f, 0.35f, 0.5f, 0.75f, 1.0f };
constexpr int NUM_SPEED_LEVELS = 6;
constexpr int DEFAULT_SPEED_LEVEL = 3;