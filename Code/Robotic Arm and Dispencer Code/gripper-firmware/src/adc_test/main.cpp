// Minimal ADC test: no motors, no protocol, no pots library. Just read GPIO1 and GPIO2.
#include <Arduino.h>

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("# ADC test: about to do the first analog read...");
}

void loop() {
  const int raw1 = analogRead(1);
  const int mv1  = (int)analogReadMilliVolts(1);
  const int raw2 = analogRead(2);
  const int mv2  = (int)analogReadMilliVolts(2);
  Serial.printf("GPIO1: raw %4d = %4d mV    GPIO2: raw %4d = %4d mV\n", raw1, mv1, raw2, mv2);
  delay(250);
}
