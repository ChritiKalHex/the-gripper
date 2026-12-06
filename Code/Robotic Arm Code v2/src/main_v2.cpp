// ===========================================================================
// ESP32-S3: 5 stepper motors driven from an Xbox controller.
//
//   Triggers LT/RT  -> M1 / M2 actuators   (LB / RB held = reverse)
//   Right stick X   -> M3 base
//   Left stick      -> M4+M5 differential wrist (up/down = pitch, left/right = roll)
//   D-pad up/down   -> speed level up / down      A = wrist home   Y = zero wrist here
//   B = stop        START = enable/free motors    BACK = status
//
// Serial commands (115200) are your originals, extended to 5 motors:
//   m1..m5 <steps>  r1..r5 <revs>  b <s1..s5>  x  v <steps/s>  e  f
//   plus: p <pitch> <roll> (wrist degrees)  h (wrist home)  z (zero wrist)  ?  g <frame>
// ===========================================================================
#include <Arduino.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include "config.h"
#include "motion.h"
#include "wrist.h"
#include "pad.h"
#include "stepper.h"
#include <WiFi.h>
#include <esp_wifi.h>
#if USE_BLUEPAD32
#include <Bluepad32.h>
#endif

static float cruiseSpeed = DEFAULT_CRUISE;   // top speed for jog and moves, "v" changes it
static bool  enabled = true;
static bool  ohReported[NUM_MOTORS];
static int   speedLevel = DEFAULT_SPEED_LEVEL;

static Pad      pad;                          // latest controller state (either source)
static uint16_t prevBtn = 0;
static uint32_t padStamp = 0;

// ---------------------------------------------------------------- helpers
static bool overheated(uint8_t i) { return digitalRead(MOTORS[i].oheat) == LOW; }
static void say(uint8_t i, const char* msg) { Serial.printf("Motor %d %s\n", i + 1, msg); }

static void setEnabled(bool on) {
  for (uint8_t i = 0; i < NUM_MOTORS; i++) {
    if (!on) mot::hardStop(axes[i]);
    digitalWrite(MOTORS[i].coff, on ? LOW : HIGH);
  }
  enabled = on;
}

static void stopAll() { for (uint8_t i = 0; i < NUM_MOTORS; i++) mot::softStop(axes[i]); }

static bool startMove(uint8_t i, long steps) {
  if (steps == 0) return false;
  if (!enabled)                         { say(i, "free");  return false; }
  if (axes[i].mode == mot::MOVE)        { say(i, "busy");  return false; }
  if (overheated(i)) { Serial.println(F("OVERHEAT - do not move")); return false; }
  mot::moveBy(axes[i], (int32_t)steps, cruiseSpeed, ACCEL);
  return true;
}

static void jogMotor(uint8_t i, float v) {
  if (overheated(i)) return;
  mot::jog(axes[i], v);
}

// ---------------------------------------------------------------- wrist
static void wristPose(float& pitch, float& roll) {
  wrist::motorToJoint((float)axes[M_WRIST_A].gen.pos, (float)axes[M_WRIST_B].gen.pos, pitch, roll);
}

// pitchNorm / rollNorm in -1..1 (already shaped), scale = speed level
static void wristJog(float pitchNorm, float rollNorm, float scale) {
  float pRate = pitchNorm * WRIST_MAX_DPS * scale;
  float rRate = rollNorm  * WRIST_MAX_DPS * scale;
  float pitch, roll;
  wristPose(pitch, roll);
  wrist::limitRates(pRate, rRate, pitch, roll);
  float vA, vB;
  wrist::jointToMotor(pRate, rRate, vA, vB);
  wrist::clampPair(vA, vB, SPEED_LIMIT);
  bool active = (vA != 0 || vB != 0);
  bool wasJog = axes[M_WRIST_A].mode == mot::JOG || axes[M_WRIST_B].mode == mot::JOG;
  if (!active && !wasJog) return;                  // don't cancel a "home" move with a idle stick
  if (overheated(M_WRIST_A) || overheated(M_WRIST_B)) return;
  mot::forceJog(axes[M_WRIST_A], vA);
  mot::forceJog(axes[M_WRIST_B], vB);
}

// Move wrist to an angle pair; both motors scaled so they arrive together.
static void wristMoveTo(float pitch, float roll) {
  if (!enabled) return;
  if (overheated(M_WRIST_A) || overheated(M_WRIST_B)) return;
  pitch = fmaxf(PITCH_MIN, fminf(PITCH_MAX, pitch));   // soft limits apply to moves too
  roll  = fmaxf(ROLL_MIN,  fminf(ROLL_MAX,  roll));
  float tA, tB;
  wrist::jointToMotor(pitch, roll, tA, tB);
  int32_t dA = (int32_t)lroundf(tA) - axes[M_WRIST_A].gen.pos;
  int32_t dB = (int32_t)lroundf(tB) - axes[M_WRIST_B].gen.pos;
  float dmax = fmaxf(fabsf((float)dA), fabsf((float)dB));
  if (dmax < 1) return;
  float big = fminf(WRIST_MOVE_DPS * wrist::k(), SPEED_LIMIT);
  float rA = fabsf((float)dA) / dmax, rB = fabsf((float)dB) / dmax;
  mot::moveBy(axes[M_WRIST_A], dA, fmaxf(big * rA, 1.0f), fmaxf(ACCEL * rA, 100.0f));
  mot::moveBy(axes[M_WRIST_B], dB, fmaxf(big * rB, 1.0f), fmaxf(ACCEL * rB, 100.0f));
}

// Call while stopped. There are no endstops: put the wrist in its neutral pose by hand first.
static void wristZero() {
  if (axes[M_WRIST_A].v != 0 || axes[M_WRIST_B].v != 0) { Serial.println(F("Wrist moving - stop first")); return; }
  axes[M_WRIST_A].gen.pos = 0; axes[M_WRIST_A].tgt = 0;
  axes[M_WRIST_B].gen.pos = 0; axes[M_WRIST_B].tgt = 0;
  Serial.println(F("Wrist zeroed"));
}

// ---------------------------------------------------------------- status / help
static void printHelp() {
  Serial.println();
  Serial.println(F("=== 5 MOTOR CONTROLLER ==="));
  Serial.println(F("m1..m5 <steps>   Move one motor (+/- relative)"));
  Serial.println(F("r1..r5 <revs>    Rotate one motor"));
  Serial.println(F("b <s1>..<s5>     Move several at once"));
  Serial.println(F("p <pitch> <roll> Wrist to angle (deg), coordinated"));
  Serial.println(F("h / z            Wrist home / zero here"));
  Serial.println(F("x                Stop (ramps down)"));
  Serial.println(F("v <steps/s>      Set cruise speed"));
  Serial.println(F("e / f            Enable / free all motors"));
  Serial.println(F("?                Status"));
  Serial.println(F("g lx ly rx ry lt rt btn   Controller frame (PC bridge)"));
  Serial.println(F("==========================="));
}

static void printStatus() {
  float pitch, roll;
  wristPose(pitch, roll);
  Serial.printf("Cruise %.0f steps/s | speed level %.2f | %s\n", cruiseSpeed, SPEED_LEVELS[speedLevel], enabled ? "enabled" : "free");
  for (uint8_t i = 0; i < NUM_MOTORS; i++)
    Serial.printf("  M%d pos %ld  v %.0f%s\n", i + 1, (long)axes[i].gen.pos, axes[i].v, overheated(i) ? "  OVERHEAT" : "");
  Serial.printf("  Wrist pitch %.1f  roll %.1f deg\n", pitch, roll);
}

// ---------------------------------------------------------------- controller -> motors
static void applyPad(const Pad& p) {
  uint16_t pressed = p.btn & ~prevBtn;
  prevBtn = p.btn;

  if (pressed & BTN_DUP)   { if (speedLevel < NUM_SPEED_LEVELS - 1) speedLevel++; Serial.printf("Speed %.2f\n", SPEED_LEVELS[speedLevel]); }
  if (pressed & BTN_DDOWN) { if (speedLevel > 0) speedLevel--;                    Serial.printf("Speed %.2f\n", SPEED_LEVELS[speedLevel]); }
  if (pressed & BTN_B)     { stopAll(); }
  if (pressed & BTN_A)     { wristMoveTo(0, 0); }
  if (pressed & BTN_Y)     { wristZero(); }
  if (pressed & BTN_START) { setEnabled(!enabled); Serial.println(enabled ? F("Motors enabled") : F("Motors free")); }
  if (pressed & BTN_BACK)  { printStatus(); }
  // dpad left/right to send to the other esp to switch between drinks dispensed (ESP Now)
  // button X to send to the other esp to be used to serve the drink (ESP Now)
  if (!enabled) return;

  float s = SPEED_LEVELS[speedLevel];
  float vmax = cruiseSpeed * s;

  // triggers -> actuators, bumper held = reverse
  const float    trig[2] = { p.lt, p.rt };
  const uint16_t rev[2]  = { BTN_LB, BTN_RB };
  for (uint8_t i = 0; i < 2; i++) {
    float v = shapeAxis(trig[i], TRIG_DEADZONE, TRIG_EXPO) * vmax;
    if (p.btn & rev[i]) v = -v;
    jogMotor(i, v);
  }

  // right stick X -> base  (right stick Y is free for another motor/function)
  float base = shapeAxis(p.rx, STICK_DEADZONE, STICK_EXPO) * (INVERT_BASE_STICK ? -1.0f : 1.0f);
  jogMotor(M_BASE, base * vmax);

  // left stick -> wrist
  float pitch = shapeAxis(p.ly, STICK_DEADZONE, STICK_EXPO) * (INVERT_PITCH_STICK ? -1.0f : 1.0f);
  float roll  = shapeAxis(p.lx, STICK_DEADZONE, STICK_EXPO) * (INVERT_ROLL_STICK  ? -1.0f : 1.0f);
  wristJog(pitch, roll, s);
}

// ~50 Hz. If no source has updated the pad recently, act as if everything is released.
static void padTick() {
  uint32_t now = millis();
  Pad p = (now - padStamp > PAD_TIMEOUT_MS) ? Pad() : pad;
  applyPad(p);
}

// ---------------------------------------------------------------- Bluepad32 input
#if USE_BLUEPAD32
// Bit values from Bluepad32 (uni_gamepad.h). If a button doesn't respond, set
// BP_DEBUG to 1, press it, and adjust these.
static const uint8_t BP_DPAD_UP = 0x01, BP_DPAD_DOWN = 0x02, BP_DPAD_RIGHT = 0x04, BP_DPAD_LEFT = 0x08;
static const uint8_t BP_MISC_BACK = 0x02, BP_MISC_START = 0x04;
#define BP_DEBUG 0

static ControllerPtr bpPad = nullptr;

static void onConnectedController(ControllerPtr ctl) {
  if (!bpPad) { bpPad = ctl; Serial.println(F("Gamepad connected")); }
}
static void onDisconnectedController(ControllerPtr ctl) {
  if (bpPad == ctl) { bpPad = nullptr; pad = Pad(); padStamp = 0; Serial.println(F("Gamepad disconnected - stopping")); }
}

static float norm(int v, float range) { float f = v / range; return f > 1 ? 1 : (f < -1 ? -1 : f); }

static void pollBluepad() {
  BP32.update();
  ControllerPtr c = bpPad;
  if (!c || !c->isConnected() || !c->hasData() || !c->isGamepad()) return;
  Pad p;
  p.lx = norm(c->axisX(),  512.0f);  p.ly = norm(c->axisY(),  512.0f);   // up = negative
  p.rx = norm(c->axisRX(), 512.0f);  p.ry = norm(c->axisRY(), 512.0f);
  p.lt = norm(c->brake(),    1023.0f);
  p.rt = norm(c->throttle(), 1023.0f);
  uint8_t dp = c->dpad(), misc = c->miscButtons();
  if (c->a())  p.btn |= BTN_A;
  if (c->b())  p.btn |= BTN_B;
  if (c->x())  p.btn |= BTN_X;
  if (c->y())  p.btn |= BTN_Y;
  if (c->l1()) p.btn |= BTN_LB;
  if (c->r1()) p.btn |= BTN_RB;
  if (dp & BP_DPAD_UP)    p.btn |= BTN_DUP;
  if (dp & BP_DPAD_DOWN)  p.btn |= BTN_DDOWN;
  if (dp & BP_DPAD_LEFT)  p.btn |= BTN_DLEFT;
  if (dp & BP_DPAD_RIGHT) p.btn |= BTN_DRIGHT;
  if (misc & BP_MISC_START) p.btn |= BTN_START;
  if (misc & BP_MISC_BACK)  p.btn |= BTN_BACK;
  pad = p;
  padStamp = millis();   // refreshed every loop while connected: held-steady sticks don't time out
#if BP_DEBUG
  static uint32_t t = 0;
  if (millis() - t > 500) { t = millis(); Serial.printf("bp dpad=0x%02x misc=0x%02x btn=0x%04x\n", dp, misc, (unsigned)c->buttons()); }
#endif
}
#endif

// ---------------------------------------------------------------- serial commands
static bool isMotorCmd(const char* c, char letter) {
  return c[0] == letter && c[1] >= '1' && c[1] <= '0' + NUM_MOTORS && c[2] == 0;
}

static void handleLine(char* line) {
  char* tok[9];
  int n = 0;
  for (char* t = strtok(line, " "); t && n < 9; t = strtok(NULL, " ")) tok[n++] = t;
  if (!n) return;
  for (char* p = tok[0]; *p; p++) *p = tolower(*p);
  const char* c = tok[0];
  auto num  = [&](int k) -> long  { return k < n ? atol(tok[k]) : 0; };
  auto fnum = [&](int k) -> float { return k < n ? (float)atof(tok[k]) : 0.0f; };

  if (!strcmp(c, "g")) {                       // controller frame from the PC SDL3 bridge
    Pad p;
    auto f = [&](int k, float lo) { float v = num(k) / 1000.0f; return v > 1 ? 1.0f : (v < lo ? lo : v); };
    p.lx = f(1, -1); p.ly = f(2, -1); p.rx = f(3, -1); p.ry = f(4, -1);
    p.lt = f(5, 0);  p.rt = f(6, 0);
    p.btn = (uint16_t)num(7);
#if USE_BLUEPAD32
    if (bpPad && bpPad->isConnected()) return;   // wireless controller wins when both are present
#endif
    pad = p; padStamp = millis();
  }
  else if (isMotorCmd(c, 'm')) { startMove(c[1] - '1', num(1)); }
  else if (isMotorCmd(c, 'r')) { startMove(c[1] - '1', lroundf(fnum(1) * STEPS_PER_REV)); }
  else if (!strcmp(c, "b")) { for (uint8_t i = 0; i < NUM_MOTORS; i++) startMove(i, num(i + 1)); }
  else if (!strcmp(c, "p")) { wristMoveTo(fnum(1), fnum(2)); }
  else if (!strcmp(c, "h")) { wristMoveTo(0, 0); }
  else if (!strcmp(c, "z")) { wristZero(); }
  else if (!strcmp(c, "x")) { stopAll(); Serial.println(F("Stopped")); }
  else if (!strcmp(c, "v")) {
    float v = fnum(1);
    if (v < START_SPEED) v = START_SPEED;
    if (v > SPEED_LIMIT) v = SPEED_LIMIT;
    cruiseSpeed = v;
    Serial.printf("Cruise speed = %.0f\n", v);
  }
  else if (!strcmp(c, "e")) { setEnabled(true); delay(100); Serial.println(F("Motors enabled")); }
  else if (!strcmp(c, "f")) { setEnabled(false); Serial.println(F("Motors free")); }
  else if (!strcmp(c, "?")) { printStatus(); }
  else { printHelp(); }
}

static char    lineBuf[96];
static uint8_t lineLen = 0;

static void readSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (lineLen > 0) { lineBuf[lineLen] = 0; lineLen = 0; handleLine(lineBuf); }
    } else if (lineLen < sizeof(lineBuf) - 1) {
      lineBuf[lineLen++] = c;
    }
  }
}

// ---------------------------------------------------------------- motion service (~1 kHz)
static void serviceMotion(float dt) {
  for (uint8_t i = 0; i < NUM_MOTORS; i++) {
    if (overheated(i)) {
      mot::hardStop(axes[i]);                      // runs before the update, so it never steps
      if (!ohReported[i]) { Serial.printf("OVERHEAT - Motor %d stopped\n", i + 1); ohReported[i] = true; }
    } else {
      ohReported[i] = false;
    }
  }
  mot::Axis* g1[] = { &axes[M_ACT1] };
  mot::Axis* g2[] = { &axes[M_ACT2] };
  mot::Axis* g3[] = { &axes[M_BASE] };
  mot::Axis* gw[] = { &axes[M_WRIST_A], &axes[M_WRIST_B] };   // wrist motors ramp together
  mot::updateGroup(g1, 1, dt);
  mot::updateGroup(g2, 1, dt);
  mot::updateGroup(g3, 1, dt);
  mot::updateGroup(gw, 2, dt);
  for (uint8_t i = 0; i < NUM_MOTORS; i++)
    if (axes[i].done) { axes[i].done = false; say(i, "done"); }
}

// ---------------------------------------------------------------- Arduino entry points
void setup() {
  Serial.begin(115200);
  bankBegin();
#if USE_BLUEPAD32
  BP32.setup(&onConnectedController, &onDisconnectedController);
  BP32.enableVirtualDevice(false);
  // BP32.forgetBluetoothKeys();   // uncomment once if a controller refuses to pair
#endif
  delay(100);
  Serial.println(F("Motor controller ready"));
  printHelp();
}

void loop() {
  static uint32_t lastSvc = 0, lastPad = 0;
  readSerial();
#if USE_BLUEPAD32
  pollBluepad();
#endif
  uint32_t us = micros();
  if (us - lastSvc >= 1000) {
    float dt = (us - lastSvc) * 1e-6f;
    if (dt > 0.01f) dt = 0.01f;
    lastSvc = us;
    serviceMotion(dt);
  }
  uint32_t ms = millis();
  if (ms - lastPad >= 20) { lastPad = ms; padTick(); }
  delay(1);   // yield so the Bluetooth task and watchdog get time
}