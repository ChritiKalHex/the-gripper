#include <Arduino.h>
#include <ExcelStepper.h>
#include "kinematics.h"
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include "config.h"
#include "motion.h"
#include "wrist.h"
#include "pad.h"
#include "stepper.h"
#if USE_BLUEPAD32
#include <Bluepad32.h>
#endif


// Motor 1 (Actuator 1)
const uint8_t M1_PLS   = 2;
const uint8_t M1_DIR   = 3;
const uint8_t M1_COFF  = 4;
const uint8_t M1_OHEAT = 0;

// Motor 2 (Actuator 2)
const uint8_t M2_PLS   = 6;
const uint8_t M2_DIR   = 7;
const uint8_t M2_COFF  = 8;
const uint8_t M2_OHEAT = 9;

// Motor 3 (Base)
const uint8_t M3_PLS   = 10;
const uint8_t M3_DIR   = 11;
const uint8_t M3_COFF #include <cstdio>
#include <cmath>
#include "motion.h"
#include "wrist.h"
using namespace mot;

// emulate the 20 kHz ISR + 1 kHz planner loop
static void run(Axis** g, int n, float seconds, void(*cb)(float)=nullptr) {
  int ticksPerMs = TICK_HZ/1000;
  int ms = (int)(seconds*1000);
  for (int m=0;m<ms;m++){
    updateGroup(g,n,0.001f);
    for (int t=0;t<ticksPerMs;t++) for(int k=0;k<n;k++) g[k]->gen.tick();
    if (cb) cb(m*0.001f);
  }
}

int main(){
  // 1) single MOVE: exact landing
  {
    Axis a; moveBy(a, 1000, 2000, ACCEL); Axis* g[]={&a};
    run(g,1,1.0f);
    printf("MOVE 1000: pos=%d mode=%d done=%d v=%.1f\n",(int)a.gen.pos,a.mode,a.done,a.v);
    Axis b; moveBy(b, -37, 2000, ACCEL); Axis* g2[]={&b}; run(g2,1,0.5f);
    printf("MOVE -37 : pos=%d done=%d\n",(int)b.gen.pos,b.done);
    Axis c; c.gen.pos=0; moveBy(c, 5000, 2000, ACCEL); Axis* g3[]={&c}; run(g3,1,0.5f);
    jog(c,0); // zero request must not cancel
    printf("zero-jog keeps MOVE: mode=%d (2=MOVE)\n", c.mode);
  }
  // 2) wrist pitch only -> A and B identical; roll only -> opposite
  {
    Axis A,B; Axis* g[]={&A,&B};
    float a,b; wrist::jointToMotor(30,0,a,b); printf("pitch30 -> A=%.1f B=%.1f steps\n",a,b);
    wrist::jointToMotor(0,30,a,b); printf("roll30  -> A=%.1f B=%.1f steps\n",a,b);
    float p,r; wrist::motorToJoint(a,b,p,r); printf("roundtrip -> pitch=%.2f roll=%.2f\n",p,r);
    // jog diag, check A/B velocity ratio stays constant during ramp
    float vA,vB; wrist::jointToMotor(60,20,vA,vB);
    jog(A,vA); jog(B,vB);
    float maxdev=0;
    for(int m=0;m<300;m++){ updateGroup(g,2,0.001f);
      if (fabsf(A.v)>1) { float dev=fabsf(B.v/A.v - vB/vA); if(dev>maxdev) maxdev=dev; } }
    printf("jog ramp: final A=%.0f B=%.0f (want %.0f %.0f), ratio dev during ramp=%.4f\n",A.v,B.v,vA,vB,maxdev);
    // clamp preserves ratio
    float x=20000,y=10000; wrist::clampPair(x,y,SPEED_LIMIT); printf("clamp -> %.0f %.0f (2:1 kept)\n",x,y);
  }
  // 3) coordinated home from (30deg pitch, -50deg roll): both should finish together
  {
    Axis A,B; Axis* g[]={&A,&B};
    float tA,tB; wrist::jointToMotor(30,-50,tA,tB);
    A.gen.pos=(int32_t)lroundf(tA); B.gen.pos=(int32_t)lroundf(tB);
    int32_t dA=-A.gen.pos, dB=-B.gen.pos;
    float dmax=fmaxf(fabsf((float)dA),fabsf((float)dB));
    float big=WRIST_MOVE_DPS*wrist::k();
    float rA=fabsf((float)dA)/dmax, rB=fabsf((float)dB)/dmax;
    moveBy(A,dA,fmaxf(big*rA,1),fmaxf(ACCEL*rA,100));
    moveBy(B,dB,fmaxf(big*rB,1),fmaxf(ACCEL*rB,100));
    int tdoneA=-1,tdoneB=-1; float maxPathErr=0;
    int32_t sA=A.gen.pos,sB=B.gen.pos;
    for(int m=0;m<6000;m++){
      updateGroup(g,2,0.001f);
      for(int t=0;t<20;t++){A.gen.tick();B.gen.tick();}
      if(A.done&&tdoneA<0)tdoneA=m; if(B.done&&tdoneB<0)tdoneB=m;
      // path error: how far off the straight line (in steps) A/B progress fractions differ
      float fa=(float)(A.gen.pos-sA)/(float)dA, fb=(float)(B.gen.pos-sB)/(float)dB;
      float e=fabsf(fa-fb); if(e>maxPathErr)maxPathErr=e;
    }
    printf("home: dA=%d dB=%d  A done @%dms, B done @%dms, final pos A=%d B=%d, max progress mismatch=%.3f\n",
      dA,dB,tdoneA,tdoneB,(int)A.gen.pos,(int)B.gen.pos,maxPathErr);
  }
  // 4) direction reversal while jogging passes through zero cleanly
  {
    Axis a; Axis* g[]={&a}; jog(a,2000); run(g,1,0.5f); int32_t p1=a.gen.pos; jog(a,-2000); run(g,1,0.8f);
    printf("reversal: pos after fwd=%d after rev=%d v=%.0f\n",(int)p1,(int)a.gen.pos,a.v);
  }
  // 5) max rate check at SPEED_LIMIT: count steps in 1s
  {
    Axis a; Axis* g[]={&a}; jog(a,8000); run(g,1,1.0f); int32_t p0=a.gen.pos; run(g,1,1.0f);
    printf("steps in 1s at 8000 sps cmd: %d\n",(int)(a.gen.pos-p0));
  }
} = 12;
const uint8_t M3_OHEAT = 13;

// Motor 4 & Motor 5 (Wrist)
const uint8_t M4_PLS   = 14;
const uint8_t M4_DIR   = 15;
const uint8_t M4_COFF  = 16;
const uint8_t M4_OHEAT = 17;

const uint8_t M5_PLS   = 18;
const uint8_t M5_DIR   = 19;
const uint8_t M5_COFF  = 20;
const uint8_t M5_OHEAT = 21;

// Pulses per motor revolution
const long STEPS_PER_REV = 400;

// Flip this if a motor is moving wrong
const bool M1_INVERT = false;
const bool M2_INVERT = true;

// Curve things
const uint16_t START_SPEED = 200;
const uint16_t SPEED_LIMIT = 8000;
uint16_t cruiseSpeed = 2000;

// Rate of acceleration
const long RAMP_STEPS = 200;

const unsigned int DIR_SETUP_US = 50;
const unsigned int PULSE_ON_US = 10;

// Axis
// Motors can move together or on their own
enum Phase { IDLE, ACCEL, CRUISE, DECEL };

struct Axis {
  ExcelStepper stepper;
  uint8_t id;
  uint8_t pls;  uint8_t coff;
  uint8_t oheat;
  bool invert;
  bool enabled;

  Phase phase;
  long ramp;
  long cruise;

  Axis(uint8_t id_, uint8_t pls_, uint8_t dir, uint8_t coff_, uint8_t oheat_,
       bool invert_)
    : stepper(pls_, dir, START_SPEED),
      id(id_), pls(pls_), coff(coff_), oheat(oheat_), invert(invert_),
      enabled(true), phase(IDLE), ramp(0), cruise(0) {}
};

Axis axes[3] = {
  Axis(1, M1_PLS, M1_DIR, M1_COFF, M1_OHEAT, M1_INVERT),
  Axis(2, M2_PLS, M2_DIR, M2_COFF, M2_OHEAT, M2_INVERT),
  Axis(3, M3_PLS, M3_DIR, M3_COFF, M3_OHEAT, M3_INVERT)
};

bool overheated(Axis &a) {
  // Is it N.O. O.HEAT wiring with INPUT_PULLUP?
  return digitalRead(a.oheat) == LOW;
}

void releaseStepPin(Axis &a) {
  delayMicroseconds(PULSE_ON_US);
  digitalWrite(a.pls, LOW);
}

void say(Axis &a, const __FlashStringHelper *msg) {
  Serial.print(F("Motor "));
  Serial.print((int)a.id);
  Serial.print(F(" "));
  Serial.println(msg);
}

void finishMove(Axis &a) {
  a.phase = IDLE;
  releaseStepPin(a);
  say(a, F("done"));
}

void stopAxis(Axis &a) {
  if (a.phase == IDLE) return;

  a.stepper.jumpToSpeed(0);
  a.phase = IDLE;
  releaseStepPin(a);
}

bool startMove(Axis &a, long steps) {
  if (steps == 0) return false;

  if (!a.enabled) {
    say(a, F("free"));
    return false;
  }

  if (a.phase != IDLE) {
    say(a, F("busy"));
    return false;
  }

  if (overheated(a)) {
    Serial.println(F("OVERHEAT - do not move"));
    return false;
  }

  bool forward = (steps > 0) != a.invert;
  a.stepper.setDirection(
    forward ? ExcelStepper::CLOCKWISE : ExcelStepper::COUNTERCLOCKWISE
  );
  delayMicroseconds(DIR_SETUP_US);

  long n = labs(steps);
  a.ramp = (n / 2 < RAMP_STEPS) ? n / 2 : RAMP_STEPS;
  a.cruise = n - 2 * a.ramp;

  if (a.ramp > 0) {
    a.stepper.accelerate(cruiseSpeed, a.ramp);
    a.phase = ACCEL;
  } else {
    // ExcelStepper only steps once a non-stop speed is set, so start speed is set.
    a.stepper.jumpToSpeed(START_SPEED);
    a.stepper.move(a.cruise);
    a.phase = CRUISE;
  }

  return true;
}

// Called as often as possible because ExcelStepper only steps inside run().
void serviceAxis(Axis &a) {
  if (a.phase == IDLE) return;

  if (overheated(a)) {
    Serial.println(F("OVERHEAT - stopped"));
    stopAxis(a);
    return;
  }

  if (!a.stepper.run()) return;

  switch (a.phase) {
    case ACCEL:
      if (a.cruise > 0) {
        a.stepper.move(a.cruise);
        a.phase = CRUISE;
      } else {
        a.stepper.decelerate(0, a.ramp);
        a.phase = DECEL;
      }
      break;

    case CRUISE:
      if (a.ramp > 0) {
        a.stepper.decelerate(0, a.ramp);
        a.phase = DECEL;
      } else {
        a.stepper.jumpToSpeed(0);
        finishMove(a);
      }
      break;

    case DECEL:
      finishMove(a);
      break;

    default:
      break;
  }
}

void enableAxis(Axis &a, bool on) {
  if (!on) stopAxis(a);

  digitalWrite(a.coff, on ? LOW : HIGH);
  a.enabled = on;
}
// ---------------------------------------------------------------- help and status messages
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

// Command handling

void handleLine(char *line) {
  char *cmd = strtok(line, " ");
  if (!cmd) return;
  for (char *p = cmd; *p; p++) *p = tolower(*p);

  char *a1 = strtok(NULL, " ");
  char *a2 = strtok(NULL, " ");

  long x = a1 ? atol(a1) : 0;
  long y = a2 ? atol(a2) : 0;
  float f = a1 ? atof(a1) : 0.0;

  if (!strcmp(cmd, "m1")) {
    startMove(axes[0], x);
  }
  else if (!strcmp(cmd, "m2")) {
    startMove(axes[1], x);
  }
  else if (!strcmp(cmd, "m3")) {
    startMove(axes[2], x);
  }
  else if (!strcmp(cmd, "r1")) {
    startMove(axes[0], lround(f * STEPS_PER_REV));
  }
  else if (!strcmp(cmd, "r2")) {
    startMove(axes[1], lround(f * STEPS_PER_REV));
  }
  else if (!strcmp(cmd, "r3")) {
    startMove(axes[2], lround(f * STEPS_PER_REV));
  }
  else if (!strcmp(cmd, "b")) {
    startMove(axes[0], x);
    startMove(axes[1], y);
    startMove(axes[2], z);
  }
  else if (!strcmp(cmd, "x")) {
    stopAxis(axes[0]);
    stopAxis(axes[1]);
    stopAxis(axes[2]);
    Serial.println(F("Stopped"));
  }
  else if (!strcmp(cmd, "v")) {
    long v = x;
    if (v < START_SPEED) v = START_SPEED;
    if (v > SPEED_LIMIT) v = SPEED_LIMIT;
    cruiseSpeed = v;
    Serial.print(F("Cruise speed = "));
    Serial.println(v);
  }
  else if (!strcmp(cmd, "e")) {
    enableAxis(axes[0], true);
    enableAxis(axes[1], true);
    enableAxis(axes[2], true);
    delay(100);
    Serial.println(F("Motors enabled"));
  }
  else if (!strcmp(cmd, "f")) {
    enableAxis(axes[0], false);
    enableAxis(axes[1], false);
    enableAxis(axes[2], false);
    Serial.println(F("Motors free"));
  }
  else {
    printHelp();
  }
}

char lineBuf[40];
uint8_t lineLen = 0;

void readSerial() {
  while (Serial.available()) {
    char c = Serial.read();

    if (c == '\n' || c == '\r') {
      if (lineLen > 0) {
        lineBuf[lineLen] = 0;
        lineLen = 0;
        handleLine(lineBuf);
      }
    } else if (lineLen < sizeof(lineBuf) - 1) {
      lineBuf[lineLen++] = c;
    }
  }
}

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