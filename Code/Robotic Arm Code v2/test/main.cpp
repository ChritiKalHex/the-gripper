#include <Arduino.h>
#include <ExcelStepper.h>

// ---- Input mapping ----
const int  TRIGGER_ON  = 250;   // ~8000/32767 of full range
const int  TRIGGER_OFF = 125;   // ~4000/32767 of full range
const long CHUNK_STEPS = 4000;  // steps requested per held-trigger command

// const int