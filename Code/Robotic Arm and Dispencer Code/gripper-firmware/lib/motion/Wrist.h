#pragma once
// ---------------------------------------------------------------------------
// Differential wrist mixer.
//
// PITCH and ROLL are ordinary virtual Axis objects, so limits, ramps, zero/home
// and presets all work in the units you actually care about (degrees).
// This class turns their step counts into pulses for the two real motors:
//
//     motor A target = pitch + roll
//     motor B target = pitch - roll        (in steps)
//
// Both motors moving the same way = pitch. Opposite ways = roll.
// If the wrist moves the wrong way, flip invertDir on one stepper (config.h)
// or swap which motor is A/B. Gear ratio goes into stepsPerUnit.
// ---------------------------------------------------------------------------
#include "Axis.h"

class Wrist {
 public:
  Wrist(Axis& pitch, Axis& roll) : pitch_(pitch), roll_(roll) {}

  // Ticks both virtual axes, then outputs -1/0/+1 pulses for motor A and B.
  void tick(uint32_t nowUs, int& dirA, int& dirB) {
    pitch_.tick(nowUs);
    roll_.tick(nowUs);
    const long wantA = pitch_.steps() + roll_.steps();
    const long wantB = pitch_.steps() - roll_.steps();
    dirA = (wantA > motorA_) ? 1 : (wantA < motorA_) ? -1 : 0;
    dirB = (wantB > motorB_) ? 1 : (wantB < motorB_) ? -1 : 0;
    motorA_ += dirA;
    motorB_ += dirB;
  }

  long motorASteps() const { return motorA_; }
  long motorBSteps() const { return motorB_; }

 private:
  Axis& pitch_;
  Axis& roll_;
  long motorA_ = 0, motorB_ = 0;
};
