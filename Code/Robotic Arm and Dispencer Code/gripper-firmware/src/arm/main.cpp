// Arm ESP: motors + claw over USB serial
// Commands via: lib/protocol/Protocol.h

#include <Arduino.h>
#include <ESP32Servo.h>
#include "Axis.h"
#include "Wrist.h"
#include "Protocol.h"
#include "AngleSensor.h"
#include "config.h"
#include "StepperHW.h"
#include "EncoderHW.h"
#include "QuadEncoder.h"

Axis shoulder{cfg::shoulder()};
Axis elbow{cfg::elbow()};
Axis base{cfg::base()};
Axis pitch{cfg::pitch()};
Axis roll{cfg::roll()};
Wrist wrist{pitch, roll};

// index order MUST match AxisId in Protocol.h
Axis *axes[AX_COUNT] = {&shoulder, &elbow, &base, &pitch, &roll};

// M1..M5 = shoulder, elbow, base, wrist A, wrist B
StepperHW hw[5] = {StepperHW(cfg::M1_SHOULDER), StepperHW(cfg::M2_ELBOW), StepperHW(cfg::M3_BASE),
                   StepperHW(cfg::M4_WRIST_A), StepperHW(cfg::M5_WRIST_B)};

AngleSensor shoulderPot{cfg::shoulderPotCal()};
AngleSensor elbowPot{cfg::elbowPotCal()};
uint32_t lastPotUs = 0;

EncoderHW baseEnc;                                        // BEI MX212 on the base motor's rear shaft
const EncoderCal baseEncoderCal = cfg::baseEncCal();

Servo claw;
int clawDeg = cfg::CLAW_START_DEG;
bool driversEnabled = false;
float speedScale = 0.5f;                                  // master speed (D-pad / SPEED <0..1>)
float axisSpeed[AX_COUNT] = {1, 1, 1, 1, 1};              // per-axis trim (SPEED <axis> <0..1>); axis speed = master x trim
float axisAccel[AX_COUNT] = {1, 1, 1, 1, 1};              // per-axis accel scale (ACCEL <axis> <0.05..1>), as accepted by the Axis

LineReader reader;
uint32_t lastStatusMs = 0;

// Helpers
void applySpeeds() {
  for (int i = 0; i < AX_COUNT; i++) {
    axes[i]->setSpeedScale(speedScale * axisSpeed[i]);
  }
}

void setDriversEnabled(bool on) {
  driversEnabled = on;
  for (auto &m : hw) {
    m.setEnabled(on);
  }

  for (auto *a : axes) {
    a->setEnabled(on); // also cancels stale jogs/moves
  }
}

void stopAll() {
  for (auto *a : axes) {
    a->halt();
  }

  if (cfg::STOP_DISABLES_DRIVERS) {
    setDriversEnabled(false);
  }
}

bool wristIsMoving() {
  return pitch.velocity() != 0.0f || roll.velocity() != 0.0f;
}

void sendStatus() {
  // pos: mm for SH/EL, degrees for BASE/PITCH/ROLL. pot: filtered mV, used for calibration.
  // ang: degrees (shoulder, elbow, forearm from ground). ok: 0 = wiper at a rail or disconnected.
  // enc: base encoder counts since boot (4x decode). slip: base degrees between where the step pulses
  // say the shaft is and where the encoder says it is; ~0 = no lost steps, nan until
  // cfg::BASE_STEPS_PER_MOTOR_REV is set.
  // aspd / acc: per-axis speed trim and accel scale (SH,EL,BASE,PITCH,ROLL), each 0..1.
  const float sh = shoulderPot.angleDeg(), el = elbowPot.angleDeg();
  const int64_t encCounts = baseEnc.counts();
  const float slipDeg = (float)(slipSteps(baseEncoderCal, encCounts, base.steps()) / base.config().stepsPerUnit);
  Serial.printf("STAT en=%d spd=%.2f pos=%.2f,%.2f,%.2f,%.2f,%.2f claw=%d lim=%d,%d,%d,%d,%d "
                "pot=%.0f,%.0f ang=%.1f,%.1f,%.1f ok=%d,%d enc=%ld slip=%.3f "
                "aspd=%.2f,%.2f,%.2f,%.2f,%.2f acc=%.2f,%.2f,%.2f,%.2f,%.2f\n",
                driversEnabled, speedScale,
                shoulder.position(), elbow.position(), base.position(), pitch.position(), roll.position(),
                clawDeg,
                shoulder.limitState(), elbow.limitState(), base.limitState(), pitch.limitState(), roll.limitState(),
                shoulderPot.raw(), elbowPot.raw(), sh, el, sh + el,
                shoulderPot.ok(), elbowPot.ok(),
                (long)encCounts, slipDeg,
                axisSpeed[0], axisSpeed[1], axisSpeed[2], axisSpeed[3], axisSpeed[4],
                axisAccel[0], axisAccel[1], axisAccel[2], axisAccel[3], axisAccel[4]);
}

void ok() {
  Serial.println("OK");
}

void err(const char *why) {
  Serial.print("ERR ");
  Serial.println(why);
}

void handleLine(const char *line) {
  Command c;
  if (!parseCommand(line, c)) {
    err(c.err ? c.err : "parse");
    return;
  }
  const uint32_t now = micros();

  switch (c.type) {
    case Cmd::Id:
      Serial.println("ID arm");
      return;

    case Cmd::Ping:
      Serial.println("PONG");
      return;

    case Cmd::Status:
      sendStatus();
      return;

    case Cmd::Enable:
      setDriversEnabled(c.value != 0);
      ok();
      return;

    case Cmd::Stop:
      stopAll();
      ok();
      return;

    case Cmd::Jog:
      // No "OK" reply: the Pi will stream jogs at ~20-50 Hz.
      if (driversEnabled)
        axes[c.axis]->jog(c.value, now);
      return;

    case Cmd::Move:
      if (!driversEnabled) {
        err("disabled");
        return;
      }
      axes[c.axis]->moveTo(c.value);
      ok();
      return;

    case Cmd::Speed:
      speedScale = constrain(c.value, 0.0f, 1.0f);
      applySpeeds();
      ok();
      return;

    case Cmd::AxisSpeed:
      // Takes effect on the next tick, even mid-motion: the axis ramps to the new speed at its own accel.
      axisSpeed[c.axis] = constrain(c.value, 0.0f, 1.0f);
      applySpeeds();
      ok();
      return;

    case Cmd::Accel:
      // Refused while this axis is moving: braking distance (and so the soft-limit stop) depends on accel.
      if (!axes[c.axis]->setAccelScale(c.value)) {
        err("axis moving");
        return;
      }
      axisAccel[c.axis] = axes[c.axis]->accelScale();   // report what the Axis actually accepted (it clamps)
      ok();
      return;

    case Cmd::Home:
      if (wristIsMoving()) {
        err("wrist moving");
        return;
      }
      pitch.setHomeHere();
      roll.setHomeHere();
      ok();
      return;

    case Cmd::Zero:
      if (wristIsMoving()) {
        err("wrist moving");
        return;
      }
      pitch.setZeroHere();
      roll.setZeroHere();
      ok();
      return;

    case Cmd::ZeroReset:
      pitch.resetZeroToHome();
      roll.resetZeroToHome();
      ok();
      return;

    case Cmd::SetPos:
      // Re-bases to a position the Pi measured with an absolute sensor; no motion.
      if (!axes[c.axis]->setAbsPosition(c.value)) {
        err("axis moving");
        return;
      }
      ok();
      return;

    case Cmd::Claw:
      clawDeg = constrain((int)c.value, cfg::CLAW_MIN_DEG, cfg::CLAW_MAX_DEG);
      claw.write(clawDeg);
      ok();
      return;

    default:
      err("not an arm command");
      return;
  }
}

void setup() {
  Serial.begin(115200);
  // The first ADC use must be analogRead() here: this call order is known to work from our bare adc_test.
  analogReadResolution(12);
  (void)analogRead(cfg::PIN_POT_SHOULDER);
  (void)analogRead(cfg::PIN_POT_ELBOW);

  for (auto &m : hw) {
    m.begin();
  }

  baseEnc.begin(cfg::PIN_BASE_ENC_A, cfg::PIN_BASE_ENC_B, cfg::BASE_ENC_FILTER_CYCLES);

  claw.setPeriodHertz(50);
  claw.attach(cfg::PIN_CLAW, 500, 2400);
  claw.write(clawDeg);
  setDriversEnabled(false); // stays disabled until EN 1

  applySpeeds();

  Serial.println("# arm ESP ready (disabled). Try: ID? / EN 1 / JOG SH 0.5 / STOP");
}

void readCommands() {
  while (Serial.available()) {
    if (reader.feed((char)Serial.read())) {
      handleLine(reader.line());
    }
  }
}

// Must run every loop pass without blocking, or step pulses stall.
void stepMotors() {
  const uint32_t now = micros();
  int d;

  if ((d = shoulder.tick(now))) {
    hw[0].pulse(d);
  } if ((d = elbow.tick(now))) {
    hw[1].pulse(d);
  } if ((d = base.tick(now))) {
    hw[2].pulse(d);
  }

  int a = 0;
  int b = 0;
  wrist.tick(now, a, b);

  if (a) {
    hw[3].pulse(a);
  } if (b) {
    hw[4].pulse(b);
  }
}

// One sample per pot per period: a burst of reads would stall stepping.
void samplePots() {
  const uint32_t now = micros();
  if (now - lastPotUs >= cfg::POT_PERIOD_US) {
    lastPotUs = now;
    shoulderPot.addSample((float)analogReadMilliVolts(cfg::PIN_POT_SHOULDER));
    elbowPot.addSample((float)analogReadMilliVolts(cfg::PIN_POT_ELBOW));
  }
}

void sendPeriodicStatus() {
  const uint32_t ms = millis();
  if (ms - lastStatusMs >= cfg::STATUS_PERIOD_MS) {
    lastStatusMs = ms;
    sendStatus();
  }
}

void loop() {
  readCommands();
  stepMotors();
  samplePots();
  sendPeriodicStatus();
}