#include "Axis.h"

namespace {
inline float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }
inline bool  has(float v) { return v == v; }  // false only for NAN
}

void Axis::setEnabled(bool on) {
  halt();               // never carry stale commands across an enable/disable
  enabled_ = on;
}

void Axis::setSpeedScale(float s) { speed_ = clampf(s, 0.0f, 1.0f); }

bool Axis::setAccelScale(float s) {
  if (!has(s)) return false;
  if (vel_ != 0.0f) return false;   // see the comment in Axis.h: never retune braking mid-motion
  accelScale_ = clampf(s, kMinAccelScale, 1.0f);
  return true;
}

void Axis::jog(float v, uint32_t nowUs) {
  v = clampf(v, -1.0f, 1.0f);
  if (v == 0.0f) {
    // A stick sitting in its deadzone streams JOG 0. That must NOT cancel a
    // preset MOVE the dashboard just started, so it only stops an active jog.
    if (mode_ == Mode::Jog) { jogCmd_ = 0; jogStampUs_ = nowUs; }
    return;
  }
  mode_ = Mode::Jog;    // a real stick push overrides a MOVE
  jogCmd_ = v;
  jogStampUs_ = nowUs;
}

void Axis::moveTo(float userPos) {
  float abs = userPos + (float)(zeroSteps_ - homeSteps_) / cfg_.stepsPerUnit;
  if (has(cfg_.minPos)) abs = fmaxf(abs, cfg_.minPos);
  if (has(cfg_.maxPos)) abs = fminf(abs, cfg_.maxPos);
  targetAbs_ = abs;
  mode_ = Mode::Move;
}

void Axis::halt() {
  mode_ = Mode::Idle;
  jogCmd_ = 0;
  vel_ = 0;
  accum_ = 0;
}

void Axis::setHomeHere()      { homeSteps_ = steps_; zeroSteps_ = steps_; }
void Axis::setZeroHere()      { zeroSteps_ = steps_; }
void Axis::resetZeroToHome()  { zeroSteps_ = homeSteps_; }

bool Axis::setAbsPosition(float absPos) {
  if (mode_ != Mode::Idle || vel_ != 0.0f) return false;
  const long zeroOff = zeroSteps_ - homeSteps_;
  homeSteps_ = steps_ - lroundf(absPos * cfg_.stepsPerUnit);
  zeroSteps_ = homeSteps_ + zeroOff;
  return true;
}

float Axis::absPosition() const { return (float)(steps_ - homeSteps_) / cfg_.stepsPerUnit; }
float Axis::position()    const { return (float)(steps_ - zeroSteps_) / cfg_.stepsPerUnit; }

int Axis::tick(uint32_t nowUs) {
  if (!started_) { lastUs_ = nowUs; started_ = true; return 0; }
  float dt = (float)(uint32_t)(nowUs - lastUs_) * 1e-6f;
  lastUs_ = nowUs;
  if (dt > 0.05f) dt = 0.05f;  // don't integrate a huge gap (e.g. after a long print)

  if (!enabled_) { vel_ = 0; accum_ = 0; return 0; }

  const float a    = cfg_.accel * accelScale_;   // used for the ramp AND for every braking distance below
  const float vmax = cfg_.maxSpeed * speed_;

  // 1) What speed do we WANT right now?
  float vDes = 0;
  if (mode_ == Mode::Jog) {
    if ((uint32_t)(nowUs - jogStampUs_) > kJogTimeoutUs) { jogCmd_ = 0; mode_ = Mode::Idle; }
    else vDes = jogCmd_ * vmax;
  } else if (mode_ == Mode::Move) {
    const float err = targetAbs_ - absPosition();
    if (fabsf(err) * cfg_.stepsPerUnit < 0.5f) {
      mode_ = Mode::Idle; vel_ = 0; accum_ = 0;            // arrived
    } else {
      // brake so we stop exactly at the target: v = sqrt(2*a*distance)
      const float vStop = sqrtf(2.0f * a * fabsf(err));
      vDes = copysignf(fminf(vmax, vStop), err);
    }
  }

  // 2) Soft limits: brake early enough to stop AT the limit, never past it.
  limit_ = 0;
  const float pos      = absPosition();
  const float stopDist = (vel_ * vel_) / (2.0f * a);
  if (has(cfg_.maxPos)) {
    if (pos >= cfg_.maxPos) { limit_ = 1;  if (vel_ > 0) vel_ = 0; if (vDes > 0) vDes = 0; }
    else if (vel_ > 0 && pos + stopDist >= cfg_.maxPos) vDes = 0;
  }
  if (has(cfg_.minPos)) {
    if (pos <= cfg_.minPos) { limit_ = -1; if (vel_ < 0) vel_ = 0; if (vDes < 0) vDes = 0; }
    else if (vel_ < 0 && pos - stopDist <= cfg_.minPos) vDes = 0;
  }

  // 3) Ramp actual speed toward desired speed, limited by accel.
  const float dv = a * dt;
  if (vel_ < vDes)      vel_ = fminf(vel_ + dv, vDes);
  else if (vel_ > vDes) vel_ = fmaxf(vel_ - dv, vDes);

  // 4) Phase accumulator: every time we've "earned" a whole step, emit it.
  accum_ += vel_ * cfg_.stepsPerUnit * dt;
  accum_ = clampf(accum_, -2.0f, 2.0f);  // if the loop stalls, don't burst-step later
  if (accum_ >= 1.0f)  { accum_ -= 1.0f; steps_++; return +1; }
  if (accum_ <= -1.0f) { accum_ += 1.0f; steps_--; return -1; }
  return 0;
}