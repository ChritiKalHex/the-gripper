// Host-side tests: pio test -e native
#include <unity.h>
#include <math.h>
#include <string.h>
#include "Axis.h"
#include "Wrist.h"
#include "Protocol.h"

void setUp(void) {}
void tearDown(void) {}

// Axis boots disabled at speed scale 0.5.
static void full(Axis &a) {
  a.setEnabled(true);
  a.setSpeedScale(1.0f);
}

static AxisConfig cfg100() {
  AxisConfig c;
  c.stepsPerUnit = 100;
  c.maxSpeed = 10;
  c.accel = 20; // 10 u/s, 20 u/s^2
  return c;
}

/** Simulates durUs of a 50 us loop; a nonzero jogV is refreshed every 100 ms, as the Pi would. */
static void run(Axis &a, uint32_t &t, uint32_t durUs, float jogV = 0) {
  const uint32_t end = t + durUs;
  uint32_t nextJog = t;
  while ((int32_t)(end - t) > 0) {
    if (jogV != 0 && (int32_t)(t - nextJog) >= 0) {
      a.jog(jogV, t);
      nextJog = t + 100000;
    }

    a.tick(t);
    t += 50;
  }
}

void test_jog_accelerates_and_moves() {
  Axis a(cfg100());
  uint32_t t = 1000;
  full(a);
  run(a, t, 2000000, 1.0f);
  // 0.5 s ramp (2.5 u) + 1.5 s cruise (15 u) = 17.5 u
  TEST_ASSERT_FLOAT_WITHIN(0.6f, 17.5f, a.position());
}

void test_disabled_never_steps() {
  Axis a(cfg100());
  uint32_t t = 1000;
  run(a, t, 500000, 1.0f);
  TEST_ASSERT_EQUAL(0, a.steps());
}

void test_jog_expires_without_refresh() {
  Axis a(cfg100());
  uint32_t t = 1000;
  full(a);
  a.jog(1.0f, t); // never refreshed
  run(a, t, 1000000);
  TEST_ASSERT_EQUAL_FLOAT(0.0f, a.velocity());
  TEST_ASSERT_TRUE(a.position() < 3.0f);
}

void test_soft_limit_never_exceeded() {
  AxisConfig c = cfg100();
  c.minPos = 0;
  c.maxPos = 10;
  Axis a(c);
  uint32_t t = 1000;
  full(a);
  run(a, t, 5000000, 1.0f); // keeps pushing long past the limit
  TEST_ASSERT_TRUE(a.absPosition() <= 10.0f + 0.011f);
  TEST_ASSERT_TRUE(a.absPosition() > 9.5f);
  run(a, t, 1000000, -1.0f); // backing away must still work
  TEST_ASSERT_TRUE(a.absPosition() < 9.0f);
}

void test_move_reaches_target() {
  Axis a(cfg100());
  uint32_t t = 1000;
  full(a);
  a.moveTo(5.0f);
  run(a, t, 3000000);
  TEST_ASSERT_FLOAT_WITHIN(0.011f, 5.0f, a.position());
  TEST_ASSERT_TRUE(a.mode() == Axis::Mode::Idle);
  TEST_ASSERT_EQUAL_FLOAT(0.0f, a.velocity());
}

void test_idle_stick_does_not_cancel_move() {
  Axis a(cfg100());
  uint32_t t = 1000;
  full(a);
  a.moveTo(5.0f);
  a.jog(0.0f, t); // a centered stick streams zeros
  TEST_ASSERT_TRUE(a.mode() == Axis::Mode::Move);
  a.jog(0.5f, t); // a real push overrides the move
  TEST_ASSERT_TRUE(a.mode() == Axis::Mode::Jog);
}

void test_zero_moves_but_limits_do_not() {
  AxisConfig c = cfg100();
  c.minPos = 0;
  c.maxPos = 10;
  Axis a(c);
  uint32_t t = 1000;
  full(a);
  a.moveTo(5.0f);
  run(a, t, 3000000);
  a.setZeroHere(); // gamepad Y
  TEST_ASSERT_FLOAT_WITHIN(0.011f, 0.0f, a.position());
  TEST_ASSERT_FLOAT_WITHIN(0.011f, 5.0f, a.absPosition());
  a.moveTo(20.0f); // past the limit
  run(a, t, 3000000);
  TEST_ASSERT_FLOAT_WITHIN(0.02f, 10.0f, a.absPosition()); // limits stay absolute, not zero-relative
  a.resetZeroToHome(); // gamepad Y twice
  TEST_ASSERT_FLOAT_WITHIN(0.02f, a.absPosition(), a.position());
}

void test_halt_is_instant() {
  Axis a(cfg100());
  uint32_t t = 1000;
  full(a);
  run(a, t, 1000000, 1.0f);
  TEST_ASSERT_TRUE(a.velocity() > 5.0f);
  a.halt();
  TEST_ASSERT_EQUAL_FLOAT(0.0f, a.velocity());
  long s = a.steps();
  run(a, t, 500000);
  TEST_ASSERT_EQUAL(s, a.steps());
}

// ---- per-axis speed trim and accel scale ----------------------------------

void test_accel_scale_slows_the_ramp() {
  Axis fast(cfg100()), slow(cfg100());
  full(fast);
  full(slow);
  TEST_ASSERT_TRUE(slow.setAccelScale(0.25f)); // 20 -> 5 u/s^2
  uint32_t t1 = 1000, t2 = 1000;
  run(fast, t1, 500000, 1.0f);
  run(slow, t2, 500000, 1.0f);
  // After 0.5 s: 20 u/s^2 has reached the 10 u/s cap, 5 u/s^2 is only at ~2.5 u/s.
  TEST_ASSERT_FLOAT_WITHIN(0.5f, 10.0f, fast.velocity());
  TEST_ASSERT_FLOAT_WITHIN(0.5f, 2.5f, slow.velocity());
  // And it still gets to full speed eventually (0.5 s -> 2 s).
  run(slow, t2, 2000000, 1.0f);
  TEST_ASSERT_FLOAT_WITHIN(0.1f, 10.0f, slow.velocity());
}

void test_accel_scale_is_clamped_and_reported() {
  Axis a(cfg100());
  TEST_ASSERT_TRUE(a.setAccelScale(0.0f));
  TEST_ASSERT_EQUAL_FLOAT(Axis::kMinAccelScale, a.accelScale()); // never ~0: braking math divides by accel
  TEST_ASSERT_TRUE(a.setAccelScale(7.0f));
  TEST_ASSERT_EQUAL_FLOAT(1.0f, a.accelScale());
  TEST_ASSERT_FALSE(a.setAccelScale(NAN));
  TEST_ASSERT_EQUAL_FLOAT(1.0f, a.accelScale());
}

void test_accel_scale_refused_while_moving() {
  Axis a(cfg100());
  uint32_t t = 1000;
  full(a);
  run(a, t, 500000, 1.0f);
  TEST_ASSERT_TRUE(a.velocity() > 1.0f);
  TEST_ASSERT_FALSE(a.setAccelScale(0.1f));
  TEST_ASSERT_EQUAL_FLOAT(1.0f, a.accelScale());
  a.halt();
  TEST_ASSERT_TRUE(a.setAccelScale(0.1f)); // fine once it is standing still
  TEST_ASSERT_EQUAL_FLOAT(0.1f, a.accelScale());
}

void test_soft_limit_holds_at_low_accel() {
  AxisConfig c = cfg100();
  c.minPos = 0;
  c.maxPos = 10;
  Axis a(c);
  uint32_t t = 1000;
  full(a);
  TEST_ASSERT_TRUE(a.setAccelScale(Axis::kMinAccelScale)); // 1 u/s^2: a 10 u/s axis needs 50 u to stop...
  run(a, t, 20000000, 1.0f);                               // ...so it must start braking very early
  TEST_ASSERT_TRUE(a.absPosition() <= 10.0f + 0.011f);
  TEST_ASSERT_TRUE(a.absPosition() > 5.0f);
}

void test_move_stops_on_target_at_low_accel() {
  Axis a(cfg100());
  uint32_t t = 1000;
  full(a);
  TEST_ASSERT_TRUE(a.setAccelScale(0.1f));
  a.moveTo(5.0f);
  run(a, t, 8000000);
  TEST_ASSERT_FLOAT_WITHIN(0.011f, 5.0f, a.position());
  TEST_ASSERT_TRUE(a.mode() == Axis::Mode::Idle);
}

void test_speed_scale_limits_cruise_speed() {
  Axis a(cfg100());
  a.setEnabled(true);
  a.setSpeedScale(0.5f * 0.4f); // master 50% x axis trim 40% = 20% of 10 u/s
  uint32_t t = 1000;
  run(a, t, 2000000, 1.0f);
  TEST_ASSERT_FLOAT_WITHIN(0.05f, 2.0f, a.velocity());
}

static void runWrist(Wrist &w, Axis &p, Axis &r, uint32_t &t, uint32_t durUs, float pv, float rv,
                     long &cntA, long &cntB) {
  const uint32_t end = t + durUs;
  uint32_t nextJog = t;
  while ((int32_t)(end - t) > 0) {
    if ((int32_t)(t - nextJog) >= 0) {
      p.jog(pv, t);
      r.jog(rv, t);
      nextJog = t + 100000;
    }

    int a = 0, b = 0;
    w.tick(t, a, b);
    cntA += a;
    cntB += b;
    t += 50;
  }
}

void test_wrist_pitch_moves_both_same_way() {
  Axis p(cfg100()), r(cfg100());
  Wrist w(p, r);
  full(p);
  full(r);
  uint32_t t = 1000;
  long A = 0, B = 0;
  runWrist(w, p, r, t, 1000000, 1.0f, 0.0f, A, B);
  TEST_ASSERT_TRUE(A > 500);
  TEST_ASSERT_EQUAL(A, B);
}

void test_wrist_roll_moves_motors_opposite() {
  Axis p(cfg100()), r(cfg100());
  Wrist w(p, r);
  full(p);
  full(r);
  uint32_t t = 1000;
  long A = 0, B = 0;
  runWrist(w, p, r, t, 1000000, 0.0f, 1.0f, A, B);
  TEST_ASSERT_TRUE(A > 500);
  TEST_ASSERT_EQUAL(A, -B);
}

void test_wrist_mix_matches_pitch_plus_minus_roll() {
  Axis p(cfg100()), r(cfg100());
  Wrist w(p, r);
  full(p);
  full(r);
  uint32_t t = 1000;
  long A = 0, B = 0;
  runWrist(w, p, r, t, 1000000, 1.0f, 0.5f, A, B);
  runWrist(w, p, r, t, 300000, 0.0f, 0.0f, A, B); // let the mixer catch up
  TEST_ASSERT_EQUAL(p.steps() + r.steps(), A);
  TEST_ASSERT_EQUAL(p.steps() - r.steps(), B);
}

static Command P(const char *s, bool expect = true) {
  Command c;
  bool ok = parseCommand(s, c);
  TEST_ASSERT_EQUAL(expect, ok);
  return c;
}

void test_parser_valid() {
  TEST_ASSERT_TRUE(P("ID?").type == Cmd::Id);
  TEST_ASSERT_TRUE(P("stop").type == Cmd::Stop);
  Command c = P("JOG sh -0.5");
  TEST_ASSERT_TRUE(c.type == Cmd::Jog);
  TEST_ASSERT_EQUAL(AX_SHOULDER, c.axis);
  TEST_ASSERT_EQUAL_FLOAT(-0.5f, c.value);
  c = P("MOVE PITCH 12.5");
  TEST_ASSERT_TRUE(c.type == Cmd::Move);
  TEST_ASSERT_EQUAL(AX_PITCH, c.axis);
  c = P("JOG 2 1");
  TEST_ASSERT_EQUAL(AX_BASE, c.axis);
  c = P("EN 1");
  TEST_ASSERT_TRUE(c.type == Cmd::Enable);
  TEST_ASSERT_EQUAL_FLOAT(1, c.value);
  c = P("ZERO RESET");
  TEST_ASSERT_TRUE(c.type == Cmd::ZeroReset);
  c = P("ZERO");
  TEST_ASSERT_TRUE(c.type == Cmd::Zero);
  c = P("VALVE 2 1");
  TEST_ASSERT_TRUE(c.type == Cmd::Valve);
  TEST_ASSERT_EQUAL(2, c.axis);
  c = P("  speed   0.25 ");
  TEST_ASSERT_TRUE(c.type == Cmd::Speed);
}

void test_parser_speed_and_accel() {
  Command c = P("SPEED 0.25");
  TEST_ASSERT_TRUE(c.type == Cmd::Speed); // still the master scale
  TEST_ASSERT_EQUAL_FLOAT(0.25f, c.value);
  c = P("SPEED 0"); // "0" with no second number is a value, not the shoulder
  TEST_ASSERT_TRUE(c.type == Cmd::Speed);
  TEST_ASSERT_EQUAL_FLOAT(0.0f, c.value);
  c = P("speed el 0.4");
  TEST_ASSERT_TRUE(c.type == Cmd::AxisSpeed);
  TEST_ASSERT_EQUAL(AX_ELBOW, c.axis);
  TEST_ASSERT_EQUAL_FLOAT(0.4f, c.value);
  c = P("SPEED 0 0.4"); // with two arguments the first is an axis
  TEST_ASSERT_TRUE(c.type == Cmd::AxisSpeed);
  TEST_ASSERT_EQUAL(AX_SHOULDER, c.axis);
  c = P("ACCEL ROLL 0.5");
  TEST_ASSERT_TRUE(c.type == Cmd::Accel);
  TEST_ASSERT_EQUAL(AX_ROLL, c.axis);
  TEST_ASSERT_EQUAL_FLOAT(0.5f, c.value);
  c = P("CLAW 120");
  TEST_ASSERT_TRUE(c.type == Cmd::Claw);
  TEST_ASSERT_EQUAL_FLOAT(120.0f, c.value);
}

void test_setpos_parse_and_rebase() {
  Command c = P("SETPOS el 42.5");
  TEST_ASSERT_TRUE(c.type == Cmd::SetPos);
  TEST_ASSERT_EQUAL(AX_ELBOW, c.axis);
  TEST_ASSERT_EQUAL_FLOAT(42.5f, c.value);
  P("SETPOS BASE 1", false);
  P("SETPOS SH", false);

  AxisConfig cfg;
  cfg.stepsPerUnit = 100;
  cfg.minPos = 0;
  cfg.maxPos = 100;
  cfg.maxSpeed = 20;
  cfg.accel = 200;
  Axis a(cfg);
  a.setEnabled(true);
  a.setSpeedScale(1);
  uint32_t t = 0;
  a.tick(t);

  for (int i = 0; i < 20000 && a.absPosition() < 5.0f; i++) {
    t += 100;
    a.jog(1, t);
    a.tick(t);
  }

  a.halt();
  TEST_ASSERT_TRUE(a.absPosition() >= 5.0f);
  TEST_ASSERT_TRUE(a.setAbsPosition(40.0f)); // sensor says 40 mm
  TEST_ASSERT_FLOAT_WITHIN(0.02f, 40.0f, a.absPosition());
  a.moveTo(41.0f); // limits apply to the re-based position
  for (int i = 0; i < 200000 && a.mode() != Axis::Mode::Idle; i++) {
    t += 100;
    a.tick(t);
  }

  TEST_ASSERT_FLOAT_WITHIN(0.02f, 41.0f, a.absPosition());
  a.jog(1, t);
  TEST_ASSERT_FALSE(a.setAbsPosition(10.0f)); // refused while moving
}

void test_parser_rejects_garbage() {
  P("", false);
  P("JOG", false);
  P("JOG SH", false);
  P("JOG SH abc", false);
  P("JOG NOPE 1", false);
  P("EN 2", false);
  P("EN", false);
  P("VALVE -1 1", false);
  P("VALVE 1 5", false);
  P("STOP now", false);
  P("FLY", false);
  P("JOG SH 1 2", false);
  P("ZERO FOO", false);
  P("SPEED nan", false);
  P("SPEED", false);
  P("SPEED NOPE 0.5", false);
  P("SPEED SH abc", false);
  P("SPEED 0.5 0.5", false); // 0.5 is not an axis
  P("SPEED SH 0.5 1", false);
  P("ACCEL", false);
  P("ACCEL SH", false);
  P("ACCEL 0.5", false);
  P("ACCEL NOPE 0.5", false);
  P("ACCEL SH nan", false);
  P("CLAW", false);
  P("CLAW 90 1", false);
}

void test_line_reader() {
  LineReader lr;
  const char *msg = "JOG SH 1\r\nSTOP\n";
  int lines = 0;
  char first[32] = "";
  for (const char *p = msg; *p; ++p) {
    if (lr.feed(*p)) {
      if (lines == 0) {
        strncpy(first, lr.line(), 31);
      }

      lines++;
    }
  }

  TEST_ASSERT_EQUAL(2, lines);
  TEST_ASSERT_EQUAL_STRING("JOG SH 1", first);
}

void test_line_reader_recovers_from_overlong_line() {
  LineReader lr2;
  bool got = false;
  for (int i = 0; i < 300; i++) {
    got |= lr2.feed('x');
  }

  got |= lr2.feed('\n');
  TEST_ASSERT_FALSE(got);
  bool ok = false;

  for (const char *p = "PING\n"; *p; ++p) {
    ok |= lr2.feed(*p);
  }
  TEST_ASSERT_TRUE(ok);
}

int main(int, char **) {
  UNITY_BEGIN();
  RUN_TEST(test_jog_accelerates_and_moves);
  RUN_TEST(test_disabled_never_steps);
  RUN_TEST(test_jog_expires_without_refresh);
  RUN_TEST(test_soft_limit_never_exceeded);
  RUN_TEST(test_move_reaches_target);
  RUN_TEST(test_idle_stick_does_not_cancel_move);
  RUN_TEST(test_zero_moves_but_limits_do_not);
  RUN_TEST(test_halt_is_instant);
  RUN_TEST(test_accel_scale_slows_the_ramp);
  RUN_TEST(test_accel_scale_is_clamped_and_reported);
  RUN_TEST(test_accel_scale_refused_while_moving);
  RUN_TEST(test_soft_limit_holds_at_low_accel);
  RUN_TEST(test_move_stops_on_target_at_low_accel);
  RUN_TEST(test_speed_scale_limits_cruise_speed);
  RUN_TEST(test_wrist_pitch_moves_both_same_way);
  RUN_TEST(test_wrist_roll_moves_motors_opposite);
  RUN_TEST(test_wrist_mix_matches_pitch_plus_minus_roll);
  RUN_TEST(test_parser_valid);
  RUN_TEST(test_parser_speed_and_accel);
  RUN_TEST(test_setpos_parse_and_rebase);
  RUN_TEST(test_parser_rejects_garbage);
  RUN_TEST(test_line_reader);
  RUN_TEST(test_line_reader_recovers_from_overlong_line);
  return UNITY_END();
}