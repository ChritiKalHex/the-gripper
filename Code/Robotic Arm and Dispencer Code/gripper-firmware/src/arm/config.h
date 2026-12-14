#pragma once
// ---------------------------------------------------------------------------
// Configuration file for the arm-drink-dispenser firmware.
// Edit this file to match your wiring and mechanical setup.
// ---------------------------------------------------------------------------
#include <Arduino.h>
#include "Axis.h"
#include "AngleSensor.h"

namespace cfg
{

  // ---- Driver wiring ---------------------------------------------------------
  // Set to your real GPIOs. On ESP32-S3 avoid strapping pins (0, 3, 45, 46),
  // USB pins (19, 20), and on N16R8 modules the flash/PSRAM pins (26-37).
  // enable = 255 means "not wired".
  struct DriverPins
  {
    uint8_t step, dir, enable;
    bool invertDir;
  };

  constexpr DriverPins M1_SHOULDER{4, 5, 255, false}; // UDK2120A #1 -> PK266MA
  constexpr DriverPins M2_ELBOW{21, 20, 255, false};  // UDK2120A #2 -> PK266MA
  constexpr DriverPins M3_BASE{15, 16, 255, false};   // TB6600 -> NEMA23
  constexpr DriverPins M4_WRIST_A{18, 17, 255, true}; // TB6600 -> NEMA23
  constexpr DriverPins M5_WRIST_B{7, 6, 255, true};   // TB6600 -> NEMA23 (Mirrored wiring, so invert direction)

  constexpr uint8_t PIN_CLAW = 14; // gripper servo signal

  // ---- Sensor wiring ---------------------------------------------------------
  constexpr uint8_t PIN_POT_SHOULDER = 1;
  constexpr uint8_t PIN_POT_ELBOW = 2;
  constexpr uint32_t POT_PERIOD_US = 5000;
  inline AngleCal shoulderPotCal()
  {
    AngleCal c;
    c.rawA = 500;
    c.degA = 0;
    c.rawB = 2500;
    c.degB = 90;
    return c;
  } // measure to double check
  inline AngleCal elbowPotCal()
  {
    AngleCal c;
    c.rawA = 500;
    c.degA = 0;
    c.rawB = 2500;
    c.degB = 90;
    return c;
  } // measure to double check

  // ---- Pulse timing ----------------------------------------------------------
  // Double check the min pulse width / direction setup time in each driver's datasheet.
  constexpr uint16_t PULSE_US = 5;
  constexpr uint16_t DIR_SETUP_US = 10;

  // ---- Behaviour -------------------------------------------------------------
  constexpr bool ENABLE_ACTIVE_LOW = true;
  // STOP (B button): halt motion immediately. Should it also cut driver current?
  // false = keep holding position (arm can't sag with a cup in the claw).
  // true  = release the motors. Your call; a physical E-stop still matters either way.
  constexpr bool STOP_DISABLES_DRIVERS = false;

  constexpr uint32_t STATUS_PERIOD_MS = 50; // 20 Hz telemetry to the Pi
  constexpr int CLAW_MIN_DEG = 0;           // TODO: real mechanical range
  constexpr int CLAW_MAX_DEG = 180;
  constexpr int CLAW_START_DEG = 90;

  // ---- Axis tuning -----------------------------------------------------------
  // stepsPerUnit = (steps per motor rev incl. microstepping * gear ratio) / (mm or deg per output rev)
  // Limits are HOME-relative (home = where the arm is at power-up until you add limit switches).

  inline AxisConfig shoulder()
  { // linear actuator, mm
    AxisConfig c;
    c.stepsPerUnit = 400; // measure
    c.minPos = -100;
    c.maxPos = 100; // actuator travel
    c.maxSpeed = 5;
    c.accel = 10;
    return c;
  }
  inline AxisConfig elbow()
  { // linear actuator, mm
    AxisConfig c;
    c.stepsPerUnit = 400; // measure
    c.minPos = -100;
    c.maxPos = 100; // actuator travel
    c.maxSpeed = 5;
    c.accel = 10;
    return c;
  }
  inline AxisConfig base()
  { // continuous rotation, degrees, no limits
    AxisConfig c;
    c.stepsPerUnit = 400; // measure
    c.maxSpeed = 30;
    c.accel = 60;
    return c;
  }
  inline AxisConfig pitch()
  { // wrist pitch, degrees
    AxisConfig c;
    c.stepsPerUnit = 400; // motor steps per degree of PITCH
    c.minPos = -45;
    c.maxPos = 45;
    c.maxSpeed = 40;
    c.accel = 80;
    return c;
  }
  inline AxisConfig roll()
  { // wrist roll, degrees
    AxisConfig c;
    c.stepsPerUnit = 400; // motor steps per degree of ROLL
    c.minPos = -45;
    c.maxPos = 45;
    c.maxSpeed = 40;
    c.accel = 80;
    return c;
  }

} // namespace cfg
