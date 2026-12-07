#pragma once
// ---------------------------------------------------------------------------
// AngleSensor: turns noisy potentiometer readings into a stable angle (degrees).
//
// Pure math: no Arduino, so it also runs in `pio test -e native`.
// Feed it raw readings (we use millivolts); read back degrees.
//
//   1. median of the last 3 samples  -> throws away single-sample spikes
//                                        (stepper drivers are electrically noisy)
//   2. exponential moving average    -> smooths what's left
//   3. two-point calibration         -> reading -> degrees (handles mounting
//                                        offset, pot gain AND direction)
// ---------------------------------------------------------------------------

struct AngleCal {
  float rawA = 500.0f,  degA = 0.0f;     // "when the reading is rawA, the joint is at degA"
  float rawB = 2500.0f, degB = 90.0f;    // ...and at rawB it is at degB (swap the degrees to flip direction)
};

class AngleSensor {
 public:
  // alpha: 1.0 = no smoothing, 0.1 = heavy. At 200 samples/s, 0.15 is ~30 ms.
  // okMin/okMax: readings outside this window mean the wiper is at/near a rail
  //              (pot at its end stop, ADC saturated, or a wire fell off).
  explicit AngleSensor(const AngleCal& cal, float alpha = 0.15f,
                       float okMin = 100.0f, float okMax = 3000.0f)
      : cal_(cal), alpha_(alpha), okMin_(okMin), okMax_(okMax) {}

  void  addSample(float raw);
  float raw() const { return filt_; }     // filtered reading, same unit you feed in
  float angleDeg() const;                    // NAN until the first sample / if calibration is degenerate
  bool  ok() const;                       // have data AND away from the rails

 private:
  AngleCal cal_;
  float alpha_, okMin_, okMax_;
  float hist_[3] = {0, 0, 0};
  float filt_ = 0;
  bool  have_ = false;
};