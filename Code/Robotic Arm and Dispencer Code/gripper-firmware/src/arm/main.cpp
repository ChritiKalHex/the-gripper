// ===========================================================================
//  ARM ESP: motors + claw.  Talks to the Pi over USB serial (or to you, in the
//  PlatformIO monitor). See lib/protocol/Protocol.h for the command list.
// ===========================================================================
#include <Arduino.h>
#include <ESP32Servo.h>
#include "Axis.h"
#include "Wrist.h"
#include "Protocol.h"
#include "AngleSensor.h"
#include "config.h"
#include "StepperHW.h"

// ---- the arm ---------------------------------------------------------------
Axis shoulder{cfg::shoulder()};
Axis elbow{cfg::elbow()};
Axis base{cfg::base()};
Axis pitch{cfg::pitch()};
Axis roll{cfg::roll()};
Wrist wrist{pitch, roll};

// index order MUST match AxisId in Protocol.h
Axis* axes[AX_COUNT] = {&shoulder, &elbow, &base, &pitch, &roll};

// M1..M5 = shoulder, elbow, base, wrist A, wrist B
StepperHW hw[5] = {StepperHW(cfg::M1_SHOULDER), StepperHW(cfg::M2_ELBOW), StepperHW(cfg::M3_BASE),
                   StepperHW(cfg::M4_WRIST_A),  StepperHW(cfg::M5_WRIST_B)};

AngleSensor shoulderPot{cfg::shoulderPotCal()};
AngleSensor elbowPot{cfg::elbowPotCal()};
uint32_t lastPotUs = 0;

Servo claw;
int clawDeg = cfg::CLAW_START_DEG;
bool driversEnabled = false;
float speedScale = 0.5f;

LineReader reader;
uint32_t lastStatusMs = 0;

// ---- helpers ---------------------------------------------------------------
void setDriversEnabled(bool on) {
  driversEnabled = on;
  for (auto& m : hw) m.setEnabled(on);
  for (auto* a : axes) a->setEnabled(on);   // also cancels stale jogs/moves
}

void stopAll() {
  for (auto* a : axes) a->halt();
  if (cfg::STOP_DISABLES_DRIVERS) setDriversEnabled(false);
}

bool wristIsMoving() { return pitch.velocity() != 0.0f || roll.velocity() != 0.0f; }

void sendStatus() {
  // pos = user coords (mm for SH/EL, degrees for BASE/PITCH/ROLL).
  // pot = filtered pot readings in mV (use these to calibrate); ang = shoulder, elbow, forearm-from-ground
  // in degrees; ok = pot reading sane (0 = wiper at a rail / disconnected).
  const float sh = shoulderPot.angleDeg(), el = elbowPot.angleDeg();
  Serial.printf("STAT en=%d spd=%.2f pos=%.2f,%.2f,%.2f,%.2f,%.2f claw=%d lim=%d,%d,%d,%d,%d "
                "pot=%.0f,%.0f ang=%.1f,%.1f,%.1f ok=%d,%d\n",
                driversEnabled, speedScale,
                shoulder.position(), elbow.position(), base.position(), pitch.position(), roll.position(),
                clawDeg,
                shoulder.limitState(), elbow.limitState(), base.limitState(), pitch.limitState(), roll.limitState(),
                shoulderPot.raw(), elbowPot.raw(), sh, el, sh + el,
                shoulderPot.ok(), elbowPot.ok());
}

void ok()                  { Serial.println("OK"); }
void err(const char* why)  { Serial.print("ERR "); Serial.println(why); }

// ---- command handling ------------------------------------------------------
void handleLine(const char* line) {
  Command c;
  if (!parseCommand(line, c)) { err(c.err ? c.err : "parse"); return; }
  const uint32_t now = micros();

  switch (c.type) {
    case Cmd::Id:     Serial.println("ID arm"); return;
    case Cmd::Ping:   Serial.println("PONG"); return;
    case Cmd::Status: sendStatus(); return;

    case Cmd::Enable: setDriversEnabled(c.value != 0); ok(); return;
    case Cmd::Stop:   stopAll(); ok(); return;

    case Cmd::Jog:
      // No "OK" here on purpose: the Pi streams this at ~20-50 Hz.
      if (driversEnabled) axes[c.axis]->jog(c.value, now);
      return;

    case Cmd::Move:
      if (!driversEnabled) { err("disabled"); return; }
      axes[c.axis]->moveTo(c.value);
      ok(); return;

    case Cmd::Speed:
      speedScale = constrain(c.value, 0.0f, 1.0f);
      for (auto* a : axes) a->setSpeedScale(speedScale);
      ok(); return;

    case Cmd::Home:
      if (wristIsMoving()) { err("wrist moving"); return; }
      pitch.setHomeHere(); roll.setHomeHere(); ok(); return;
    case Cmd::Zero:
      if (wristIsMoving()) { err("wrist moving"); return; }
      pitch.setZeroHere(); roll.setZeroHere(); ok(); return;
    case Cmd::ZeroReset:
      pitch.resetZeroToHome(); roll.resetZeroToHome(); ok(); return;

    case Cmd::SetPos:
      // Pot sync: the Pi measured the true position with an absolute sensor. No motion, just re-base.
      if (!axes[c.axis]->setAbsPosition(c.value)) { err("axis moving"); return; }
      ok(); return;

    case Cmd::Claw:
      clawDeg = constrain((int)c.value, cfg::CLAW_MIN_DEG, cfg::CLAW_MAX_DEG);
      claw.write(clawDeg);
      ok(); return;

    default: err("not an arm command"); return;
  }
}

// ---- Arduino entry points --------------------------------------------------
void setup() {
  Serial.begin(115200);
  // Warm up the ADC through analogRead() BEFORE anything else touches it (this is the call order our bare
  // adc_test used, which worked). First use of the ADC driver happens here, not mid-loop.
  analogReadResolution(12);
  (void)analogRead(cfg::PIN_POT_SHOULDER);
  (void)analogRead(cfg::PIN_POT_ELBOW);
  for (auto& m : hw) m.begin();
  claw.setPeriodHertz(50);
  claw.attach(cfg::PIN_CLAW, 500, 2400);
  claw.write(clawDeg);
  setDriversEnabled(false);                 // boot DISABLED; the Pi/you must send EN 1
  for (auto* a : axes) a->setSpeedScale(speedScale);
  Serial.println("# arm ESP ready (disabled). Try: ID? / EN 1 / JOG SH 0.5 / STOP");
}

void loop() {
  // 1) read commands (non-blocking)
  while (Serial.available()) {
    if (reader.feed((char)Serial.read())) handleLine(reader.line());
  }

  // 2) run the motion: every axis gets ticked every pass, pulses go out immediately
  const uint32_t now = micros();
  int d;
  if ((d = shoulder.tick(now))) hw[0].pulse(d);
  if ((d = elbow.tick(now)))    hw[1].pulse(d);
  if ((d = base.tick(now)))     hw[2].pulse(d);
  int a = 0, b = 0;
  wrist.tick(now, a, b);
  if (a) hw[3].pulse(a);
  if (b) hw[4].pulse(b);

  // 3) joint-angle pots: one sample each per POT_PERIOD_US (a burst of reads would stall the stepping above)
  if ((uint32_t)(now - lastPotUs) >= cfg::POT_PERIOD_US) {
    lastPotUs = now;
    shoulderPot.addSample((float)analogReadMilliVolts(cfg::PIN_POT_SHOULDER));
    elbowPot.addSample((float)analogReadMilliVolts(cfg::PIN_POT_ELBOW));
  }

  // 4) telemetry
  const uint32_t ms = millis();
  if (ms - lastStatusMs >= cfg::STATUS_PERIOD_MS) { lastStatusMs = ms; sendStatus(); }
}