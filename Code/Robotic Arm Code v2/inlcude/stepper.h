#pragma once
// ===========================================================================
// stepper.h - ESP32 hardware side: pins + one 20 kHz timer ISR for all 5 motors.
// (Replaces ExcelStepper: that library only steps when run() is polled, and 5 polled
//  motors compete with Bluetooth for loop() time. This gives hardware-timed steps.)
// ===========================================================================
#include <Arduino.h>
#include "config.h"
#include "motion.h"

#if !defined(ESP_ARDUINO_VERSION_MAJOR)
#define ESP_ARDUINO_VERSION_MAJOR 2
#endif

static mot::Axis axes[NUM_MOTORS];

// Pin numbers copied into RAM: the ISR must not read flash-resident (const) tables.
static uint8_t isrPls[NUM_MOTORS], isrDir[NUM_MOTORS];
static bool    isrInv[NUM_MOTORS];
static hw_timer_t* stepTimer = nullptr;

static void IRAM_ATTR onStepTick() {
  for (uint8_t i = 0; i < NUM_MOTORS; i++) {
    uint8_t ev = axes[i].gen.tick();
    if (!ev) continue;
    if (ev & mot::EV_DIR)     digitalWrite(isrDir[i], ((axes[i].gen.dirSign > 0) != isrInv[i]) ? HIGH : LOW);
    if (ev & mot::EV_STEP_LO) digitalWrite(isrPls[i], LOW);
    if (ev & mot::EV_STEP_HI) digitalWrite(isrPls[i], HIGH);
  }
}

static void bankBegin() {
  for (uint8_t i = 0; i < NUM_MOTORS; i++) {
    const MotorCfg& m = MOTORS[i];
    isrPls[i] = m.pls; isrDir[i] = m.dir; isrInv[i] = m.invert;
    pinMode(m.pls, OUTPUT); digitalWrite(m.pls, LOW);
    pinMode(m.dir, OUTPUT);
    digitalWrite(m.coff, LOW);            // same order as your sketch: current ON from boot
    pinMode(m.coff, OUTPUT);
    pinMode(m.oheat, INPUT_PULLUP);
    axes[i].cruise = DEFAULT_CRUISE;
  }
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  stepTimer = timerBegin(1000000);                          // 1 MHz base
  timerAttachInterrupt(stepTimer, &onStepTick);
  timerAlarm(stepTimer, 1000000 / mot::TICK_HZ, true, 0);
#else
  stepTimer = timerBegin(0, 80, true);                      // 80 MHz / 80 = 1 MHz
  timerAttachInterrupt(stepTimer, &onStepTick, true);
  timerAlarmWrite(stepTimer, 1000000 / mot::TICK_HZ, true);
  timerAlarmEnable(stepTimer);
#endif
}