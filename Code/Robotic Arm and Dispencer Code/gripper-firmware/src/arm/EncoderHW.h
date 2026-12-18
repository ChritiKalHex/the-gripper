#pragma once
// Thin pin wrapper: hardware quadrature decode on the ESP32's pulse counter (PCNT).
// This is the ONLY place that touches the encoder pins. The counting costs the main loop nothing,
// so it can't disturb step timing.
//
// A and B arrive through a 3.3 V buffer that drives the pins hard, so the library's default weak
// pull resistor is harmless and left alone (its enum spelling differs between library versions).
#include <Arduino.h>
#include <ESP32Encoder.h>

class EncoderHW {
 public:
  void begin(uint8_t pinA, uint8_t pinB, uint16_t filterCycles) {
    enc_.attachFullQuad(pinA, pinB);  // counts all 4 edges: 500 PPR -> 2000 counts/rev
    enc_.setFilter(filterCycles);     // ignore pulses shorter than this many APB cycles (max 1023)
    enc_.setCount(0);
  }

  int64_t counts() { return enc_.getCount(); }

 private:
  ESP32Encoder enc_;
};