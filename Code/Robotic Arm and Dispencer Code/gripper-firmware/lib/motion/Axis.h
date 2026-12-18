#pragma once
// ---------------------------------------------------------------------------
// Axis: one logical axis of the arm.
//
// Pure math. No Arduino, no pins, no serial, so it runs on the ESP32 *and* in
// `pio test -e native` on your laptop. You call tick() as often as you can; it
// tells you whether to emit one step pulse right now (+1 / -1) or not (0).
//
// Coordinates (this is what makes the Y button safe):
//   absolute  position = measured from HOME   -> soft limits are checked here
//   user      position = measured from ZERO   -> what JOG/MOVE/STAT talk in
// ZERO can be moved around freely (Y button) without moving the limits.
// ---------------------------------------------------------------------------
#include <stdint.h>
#include <math.h>

struct AxisConfig {
  float stepsPerUnit = 100.0f;  // steps per mm (linear) or per degree (rotary)
  float minPos = NAN;           // absolute (home-relative) limits; NAN = unlimited
  float maxPos = NAN;
  float maxSpeed = 10.0f;       // units/s when SPEED = 1.0
  float accel = 20.0f;          // units/s^2 when the accel scale is 1.0
};

class Axis {
 public:
  enum class Mode : uint8_t { Idle, Jog, Move };

  // A jog command expires if not refreshed within this time. This is the
  // "Pi crashed / cable pulled / controller died" safety net.
  static constexpr uint32_t kJogTimeoutUs = 250000;

  // The accel scale never goes below this, so a typo can't make the braking math divide by ~0.
  static constexpr float kMinAccelScale = 0.05f;

  explicit Axis(const AxisConfig& cfg = AxisConfig()) : cfg_(cfg) {}

  // --- commands ---
  void setEnabled(bool on);             // also cancels any motion in progress
  void setSpeedScale(float s);          // 0..1
  void jog(float v, uint32_t nowUs);    // v in -1..1 (fraction of max speed)
  void moveTo(float userPos);           // clamped to limits
  void halt();                          // instant stop, cancels jog + move

  // Scales cfg.accel (kMinAccelScale..1). Returns false (and changes nothing) while the axis is moving:
  // the soft-limit braking distance is v^2 / 2a, so lowering a mid-motion could carry the axis past a limit.
  bool setAccelScale(float s);

  // --- zero / home bookkeeping (never moves the motor) ---
  void setHomeHere();                   // home = here, zero = here
  void setZeroHere();                   // zero = here, home unchanged
  void resetZeroToHome();

  // --- position correction (never moves the motor) ---
  // "I now KNOW the axis is at absolute position absPos (home-relative)." Re-bases home so absPosition()
  // == absPos, keeping the zero offset and the soft limits' meaning. Returns false (and does nothing) if
  // the axis is moving. Used to cancel open-loop drift from an absolute sensor (the joint pots).
  bool setAbsPosition(float absPos);

  // --- the heartbeat: returns +1/-1 if a step pulse is due now, else 0 ---
  int tick(uint32_t nowUs);

  // --- readouts ---
  float position() const;               // user coords (from zero)
  float absPosition() const;            // from home
  float velocity() const { return vel_; }          // units/s
  float accelScale() const { return accelScale_; }
  int   limitState() const { return limit_; }      // -1 at min, +1 at max, 0 none
  long  steps() const { return steps_; }           // raw step counter since boot
  bool  enabled() const { return enabled_; }
  Mode  mode() const { return mode_; }
  const AxisConfig& config() const { return cfg_; }

 private:
  AxisConfig cfg_;
  Mode  mode_ = Mode::Idle;
  bool  enabled_ = false;               // boots DISABLED on purpose
  bool  started_ = false;
  float speed_ = 0.5f;
  float accelScale_ = 1.0f;
  float jogCmd_ = 0, targetAbs_ = 0;
  float vel_ = 0, accum_ = 0;
  long  steps_ = 0, homeSteps_ = 0, zeroSteps_ = 0;
  uint32_t lastUs_ = 0, jogStampUs_ = 0;
  int   limit_ = 0;
};