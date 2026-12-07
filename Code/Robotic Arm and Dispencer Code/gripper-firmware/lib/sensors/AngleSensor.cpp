#include "AngleSensor.h"
#include <math.h>

namespace {
inline float median3(float a, float b, float c) {
  return fmaxf(fminf(a, b), fminf(fmaxf(a, b), c));
}
}

void AngleSensor::addSample(float raw) {
  if (!have_) {                              // first sample: fill everything with it
    hist_[0] = hist_[1] = hist_[2] = raw;
    filt_ = raw;
    have_ = true;
    return;
  }
  hist_[0] = hist_[1];
  hist_[1] = hist_[2];
  hist_[2] = raw;
  const float m = median3(hist_[0], hist_[1], hist_[2]);
  filt_ += alpha_ * (m - filt_);
}

float AngleSensor::angleDeg() const {
  const float span = cal_.rawB - cal_.rawA;
  if (!have_ || span == 0.0f) return NAN;
  return cal_.degA + (filt_ - cal_.rawA) * (cal_.degB - cal_.degA) / span;
}

bool AngleSensor::ok() const {
  return have_ && filt_ >= okMin_ && filt_ <= okMax_ && cal_.rawB != cal_.rawA;
}