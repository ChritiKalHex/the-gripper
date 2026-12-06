// pio test -e native
#include <unity.h>
#include <math.h>
#include "AngleSensor.h"

void setUp(void) {}
void tearDown(void) {}

static AngleCal cal() { AngleCal c; c.rawA = 500; c.degA = 0; c.rawB = 2500; c.degB = 90; return c; }
static void feed(AngleSensor& s, float v, int n) { for (int i = 0; i < n; i++) s.addSample(v); }

void test_two_point_calibration() {
  AngleSensor s(cal());
  feed(s, 500, 5);   TEST_ASSERT_FLOAT_WITHIN(0.01f, 0.0f,  s.angleDeg());
  AngleSensor t(cal());
  feed(t, 2500, 5);  TEST_ASSERT_FLOAT_WITHIN(0.01f, 90.0f, t.angleDeg());
  AngleSensor u(cal());
  feed(u, 1500, 5);  TEST_ASSERT_FLOAT_WITHIN(0.01f, 45.0f, u.angleDeg());   // midpoint
}

void test_inverted_direction() {
  AngleCal c = cal(); c.degA = 90; c.degB = 0;          // reading goes UP while the angle goes DOWN
  AngleSensor s(c);
  feed(s, 500, 5);   TEST_ASSERT_FLOAT_WITHIN(0.01f, 90.0f, s.angleDeg());
  feed(s, 2500, 300); TEST_ASSERT_FLOAT_WITHIN(0.05f, 0.0f, s.angleDeg());
}

void test_extrapolates_beyond_cal_points() {
  AngleSensor s(cal());
  feed(s, 3000, 5);  TEST_ASSERT_FLOAT_WITHIN(0.01f, 112.5f, s.angleDeg());
}

void test_smoothing_is_gradual_but_converges() {
  AngleSensor s(cal());
  feed(s, 1000, 5);
  const float before = s.angleDeg();
  feed(s, 2000, 1);
  TEST_ASSERT_EQUAL_FLOAT(before, s.angleDeg());           // 1 sample looks like a spike: ignored
  feed(s, 2000, 1);                                       // 2nd sample confirms it's a real move
  TEST_ASSERT_TRUE(s.angleDeg() > before);                 // moved...
  TEST_ASSERT_TRUE(s.angleDeg() < 40.0f);                  // ...but not all the way at once
  feed(s, 2000, 100);
  TEST_ASSERT_FLOAT_WITHIN(0.05f, 67.5f, s.angleDeg());    // (2000-500)*90/2000
}

void test_single_sample_spike_is_rejected() {
  AngleSensor s(cal());
  feed(s, 1500, 10);
  const float steady = s.angleDeg();
  s.addSample(3000);                                      // one noise spike
  TEST_ASSERT_EQUAL_FLOAT(steady, s.angleDeg());
  s.addSample(1500);
  TEST_ASSERT_EQUAL_FLOAT(steady, s.angleDeg());
}

void test_sustained_change_still_gets_through() {
  AngleSensor s(cal());
  feed(s, 1500, 10);
  feed(s, 2000, 100);                                     // a real move, not a spike
  TEST_ASSERT_FLOAT_WITHIN(0.1f, 67.5f, s.angleDeg());
}

void test_ok_flag() {
  AngleSensor s(cal());
  TEST_ASSERT_FALSE(s.ok());                              // no data yet
  TEST_ASSERT_TRUE(isnan(s.angleDeg()));
  feed(s, 1500, 5);  TEST_ASSERT_TRUE(s.ok());
  AngleSensor lo(cal()); feed(lo, 20, 5);    TEST_ASSERT_FALSE(lo.ok());   // pegged low
  AngleSensor hi(cal()); feed(hi, 3200, 5);  TEST_ASSERT_FALSE(hi.ok());   // pegged high
}

void test_degenerate_calibration_is_safe() {
  AngleCal c = cal(); c.rawB = c.rawA;
  AngleSensor s(c); feed(s, 1000, 3);
  TEST_ASSERT_TRUE(isnan(s.angleDeg()));
  TEST_ASSERT_FALSE(s.ok());
}

int main(int, char**) {
  UNITY_BEGIN();
  RUN_TEST(test_two_point_calibration);
  RUN_TEST(test_inverted_direction);
  RUN_TEST(test_extrapolates_beyond_cal_points);
  RUN_TEST(test_smoothing_is_gradual_but_converges);
  RUN_TEST(test_single_sample_spike_is_rejected);
  RUN_TEST(test_sustained_change_still_gets_through);
  RUN_TEST(test_ok_flag);
  RUN_TEST(test_degenerate_calibration_is_safe);
  return UNITY_END();
}