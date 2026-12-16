#pragma once
// Thin pin wrapper: turns "+1 / -1" from Axis/Wrist into an actual STEP pulse.
// This is the ONLY place that touches step/dir/enable pins.
#include <Arduino.h>
#include "config.h"

class StepperHW {
public:
  explicit StepperHW(const cfg::DriverPins &p) : p_(p) {}

  void begin() {
    pinMode(p_.step, OUTPUT);
    pinMode(p_.dir, OUTPUT);
    digitalWrite(p_.step, LOW);

    if (p_.enable != 255) {
      digitalWrite(p_.enable, cfg::ENABLE_ACTIVE_LOW ? HIGH : LOW); // disabled before pin becomes output
      pinMode(p_.enable, OUTPUT);
    }
  }

  void setEnabled(bool on) {
    if (p_.enable == 255) {
      return;
    }

    digitalWrite(p_.enable, (on != cfg::ENABLE_ACTIVE_LOW) ? HIGH : LOW);
  }

  void pulse(int dir) {
    // dir = +1 or -1
    if (dir != lastDir_) {
      digitalWrite(p_.dir, ((dir > 0) != p_.invertDir) ? HIGH : LOW);
      delayMicroseconds(cfg::DIR_SETUP_US);
      lastDir_ = dir;
    }
    
    digitalWrite(p_.step, HIGH);
    delayMicroseconds(cfg::PULSE_US);
    digitalWrite(p_.step, LOW);
  }

private:
  cfg::DriverPins p_;
  int lastDir_ = 0;
};
