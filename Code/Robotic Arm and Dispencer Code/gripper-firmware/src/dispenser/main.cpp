// Dispenser ESP: relay module -> solenoid valves. Line protocol: lib/protocol.
// Commands: ID?, PING, STAT, VALVE <n> <0|1>, CLOSEALL
// SAFETY: open valves will close after WATCHDOG_MS of silence
// because of above, have Pi ping at 2+ Hz.
#include <Arduino.h>
#include "Protocol.h"

constexpr uint8_t RELAY_PINS[] = {4, 5, 6}; // GPIO: 3 of the 8 channels
constexpr int NUM_VALVES = sizeof(RELAY_PINS) / sizeof(RELAY_PINS[0]);
constexpr bool RELAY_ACTIVE_LOW = true;
constexpr uint32_t WATCHDOG_MS = 1000;
constexpr bool ONE_AT_A_TIME = true; // opening one valve will close the others if true

bool valveOpen[NUM_VALVES] = {};
LineReader reader;
uint32_t lastRxMs = 0;

void writeRelay(int i, bool open) {
  valveOpen[i] = open;
  digitalWrite(RELAY_PINS[i], (open != RELAY_ACTIVE_LOW) ? HIGH : LOW);
}

void closeAll() {
  for (int i = 0; i < NUM_VALVES; i++) {
    writeRelay(i, false);
  }
}

bool anyOpen() {
  for (int i = 0; i < NUM_VALVES; i++) {
    if (valveOpen[i]) {
      return true;
    }
  }

  return false;
}

void sendStatus() {
  Serial.print("STAT valves=");
  for (int i = 0; i < NUM_VALVES; i++) {
    Serial.print(valveOpen[i] ? '1' : '0');
    if (i < NUM_VALVES - 1) {
      Serial.print(',');
    }
  }

  Serial.println();
}

void handleLine(const char *line) {
  Command c;
  if (!parseCommand(line, c)) {
    Serial.print("ERR ");
    Serial.println(c.err ? c.err : "parse");
    return;
  }

  switch (c.type) {
    case Cmd::Id:
      Serial.println("ID dispenser");
      return;
    case Cmd::Ping:
      Serial.println("PONG");
      return;
    case Cmd::Status:
      sendStatus();
      return;
    case Cmd::CloseAll:
      closeAll();
      Serial.println("OK");
      return;
    case Cmd::Valve:
      if (c.axis >= NUM_VALVES) {
        Serial.println("ERR no such valve");
        return;
      } if (c.value != 0 && ONE_AT_A_TIME) {
        closeAll();
      }

      writeRelay(c.axis, c.value != 0);
      Serial.println("OK");
      return;
    default:
      Serial.println("ERR not a dispenser command");
      return;
  }
}

void setup() {
  // Write the inactive level before pinMode so relays cannot blip at boot.
  for (int i = 0; i < NUM_VALVES; i++) {
    digitalWrite(RELAY_PINS[i], RELAY_ACTIVE_LOW ? HIGH : LOW);
    pinMode(RELAY_PINS[i], OUTPUT);
  }

  Serial.begin(115200);
  lastRxMs = millis();
  Serial.println("# dispenser ESP ready. Try: ID? / VALVE 0 1 / CLOSEALL");
}

void loop() {
  while (Serial.available()) {
    if (reader.feed((char)Serial.read())) {
      lastRxMs = millis();
      handleLine(reader.line());
    }
  }
  
  if (anyOpen() && millis() - lastRxMs > WATCHDOG_MS) {
    closeAll();
    Serial.println("# watchdog: Pi silent, all valves closed");
  }
}
