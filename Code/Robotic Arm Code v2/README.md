# 5-Motor Xbox Controller (ESP32-S3 + Bluepad32)

Five stepper motors driven from an Xbox controller, running on an ESP32-S3:

| Motor | Job | Control |
|---|---|---|
| M1, M2 | actuators | LT / RT (LB / RB held = reverse) |
| M3 | base | right stick X |
| M4 + M5 | 2-axis differential wrist (pitch + roll) | left stick |

The controller connects **directly to the ESP32 over Bluetooth (Bluepad32)**. An optional PC
program (SDL3) can drive the same firmware over USB serial instead; the firmware does not
need it.

> **Status:** the motion and wrist logic is unit-tested on a PC (`host_test.cpp`), and the
> firmware was syntax-checked against stub Arduino/Bluepad32 headers. It has **not** been
> run on real hardware or compiled with the real ESP32 toolchain yet. The Bluepad32 button
> constants and the build template are the likeliest things to need a tweak (see
> Troubleshooting).

---

## Files

| File | Runs on | What it is |
|---|---|---|
| `main.cpp` | ESP32 | Sketch: `setup()`/`loop()`, serial commands, controller mapping, Bluepad32 input |
| `config.h` | ESP32 + PC test | **Every tunable number**: pins, speeds, wrist ratio, limits, stick feel |
| `motion.h` | ESP32 + PC test | Step generator (ISR logic) and velocity/position planner |
| `wrist.h` | ESP32 + PC test | Differential-wrist math: pitch/roll <-> motor A/B |
| `pad.h` | ESP32 | The one controller struct, button bits, stick shaping |
| `stepper_bank.h` | ESP32 | Pin setup and the 20 kHz timer interrupt |
| `host_test.cpp` | PC | Tests `motion.h` + `wrist.h` without hardware |
| `gamepad_bridge.cpp` | PC (Linux) | **Optional.** SDL3 gamepad -> serial frames |

---

## Architecture

```
 Xbox --BLE--> Bluepad32 ---+
                            +--> Pad --> mapping --> Axis planner --> timer ISR --> drivers
 PC SDL3 --USB serial ------+     (pad.h)  (main.cpp)  (motion.h)    (stepper_bank.h)
```

Three layers, each with one job:

1. **Input** produces a `Pad` (sticks -1..1, triggers 0..1, button bits). Bluepad32 and the
   PC bridge both fill the *same* struct, so the mapping exists in exactly one place.
2. **Planner** (`loop()`, ~1 kHz) turns "what the controller wants" into a smooth velocity,
   respecting acceleration limits.
3. **Step generator** (timer interrupt, 20 kHz) turns a velocity into STEP pulses for all five
   motors from one timer.

### Why these choices

- **Own timer-based step generator instead of ExcelStepper.** ExcelStepper only emits steps
  when `run()` is called, so five motors depend on `loop()` being fast and regular, while the
  Bluetooth stack also wants time. A hardware timer makes step timing independent of
  `loop()`.
- **Not FastAccelStepper.** Its ESP32-S3 support is limited to 4 steppers in some
  configurations, and its supported Arduino core versions may not match Bluepad32's.
- **Phase accumulator (DDS) stepping.** Each tick adds `inc` to a 32-bit counter; every
  overflow is one step. `inc = steps_per_second * 2^32 / 20000`. One timer, any speed per
  motor, no per-motor timers, no jitter from rounding to whole ticks.
- **Velocity jogging, not "move N steps".** Analog sticks and triggers want continuous
  speed control. Position moves still exist (`m1`, `p`, A-button home) via a braking curve.
- **Mapping lives only in the firmware.** The PC bridge is a dumb "report the controller"
  program, so wireless and wired behave identically.

### The wrist

A bevel-gear differential: both motors the same way = **pitch**, opposite = **roll**.

```
motorA = (pitch + roll) * k        k = STEPS_PER_REV * WRIST_RATIO / 360
motorB = (pitch - roll) * k
```

- Both motors ramp **together** (`updateGroup`) so a diagonal stick push doesn't curve
  while accelerating.
- If either motor would exceed the speed limit, **both** are scaled down so the pitch/roll
  mix is preserved.
- "Go home" scales each motor's speed and acceleration by its share of the distance, so both
  arrive at the same moment.
- Soft pitch/roll limits stop jogging and clamp commanded moves.

---

## Hardware

- ESP32-S3 dev board (N16R8 assumed), 2x UDK2120A drivers, 3x TB6600 drivers, 5x PK266MA steppers.

Default pins (edit `MOTORS[]` in `config.h`):

| Motor | PLS | DIR | COFF | OHEAT |
|---|---|---|---|---|
| M1 actuator 1 | 2 | 3 | 4 | 1 |
| M2 actuator 2 | 6 | 7 | 8 | 9 |
| M3 base | 10 | 11 | 12 | 13 |
| M4 wrist A | 14 | 15 | 16 | 17 |
| M5 wrist B | 38 | 39 | 40 | 41 |

Changed from the original sketch: M1 OHEAT 0 -> 1 (GPIO0 is a boot-strapping pin), and M5
18..21 -> 38..41 (GPIO19/20 are the S3's native USB pins; 38-41 are free on an N16R8
board). Avoid GPIO 26-37 on octal-PSRAM boards.

Level-shift check: the S3 outputs 3.3 V. Confirm your driver's inputs accept 3.3 V logic
(or add level shifting / use the driver's opto supply accordingly).

If you use the printed **3DPDiffWrist** by tiago (Printables, CC BY-SA 4.0,
DOI 10.5281/zenodo.23287814), credit the author and keep derivatives under CC BY-SA.

---

## Setup

### 1. Firmware

Bluepad32 on the ESP32 is *not* a normal Arduino library install. Use the Bluepad32
**ESP-IDF + Arduino template** (`ricardoquesada/esp-idf-arduino-bluepad32-template`):

1. Clone the template and open it in PlatformIO; pick its ESP32-S3 environment.
2. Copy `config.h`, `motion.h`, `wrist.h`, `pad.h`, `stepper_bank.h` into the template's
   `main/` folder.
3. Replace the template's sketch file (the one containing `setup()` / `loop()`) with
   `main.cpp`.
4. Build and upload.

To build **without Bluetooth** (serial-only testing), set `#define USE_BLUEPAD32 0` in
`config.h`.

### 2. Controller

Put the Xbox controller in pairing mode (hold the pairing button until the logo flashes
fast). It should connect within a few seconds; the serial monitor prints
`Gamepad connected`.

The ESP32-S3 only supports a **subset** of Bluetooth controllers (BLE only). Xbox models
1708 (One S), 1914 (Series) and Adaptive are listed as supported; older Xbox One
controllers need a classic ESP32 instead.

### 3. First power-up checklist

1. Set `WRIST_RATIO`, `PITCH_*`/`ROLL_*` limits and `STEPS_PER_REV` in `config.h`.
2. Set the driver current conservatively.
3. Test each motor alone over serial: `m1 400`, `m2 400`, ... then flip `invert` in
   `MOTORS[]` for any that go the wrong way.
4. Put the wrist in its neutral pose **by hand**, press **Y** (there are no endstops).
5. Start at a low speed level (default 0.5; D-pad down for slower).

---

## Controls

| Input | Action |
|---|---|
| LT / RT | M1 / M2, speed proportional to trigger |
| LB / RB (held) | reverse M1 / M2 |
| Right stick X | base (M3) |
| Left stick up/down | wrist pitch |
| Left stick left/right | wrist roll |
| D-pad up / down | speed level up / down |
| A | wrist home (pitch 0, roll 0) |
| B | stop everything (ramps down) |
| Y | set wrist zero here (only while stopped) |
| Start | enable / free all motors |
| Back | print status |

Stick shaping: deadzone 0.12, expo 2.0 (small movements = fine control). Speed levels:
0.1, 0.2, 0.35, 0.5, 0.75, 1.0 of the cruise speed.

**Failsafe:** if no controller data arrives for 300 ms (serial path), or the Bluetooth
controller disconnects, all axes ramp to a stop. Overheat on a driver hard-stops that
motor.

---

## Serial commands (115200 baud, newline-terminated)

| Command | Meaning |
|---|---|
| `m1`..`m5 <steps>` | relative move of one motor |
| `r1`..`r5 <revs>` | rotate one motor by revolutions |
| `b <s1> .. <s5>` | move several motors at once |
| `p <pitch> <roll>` | wrist to angle in degrees (coordinated, clamped to limits) |
| `h` / `z` | wrist home / zero here |
| `x` | stop (ramps down) |
| `v <steps/s>` | set cruise speed (200..8000) |
| `e` / `f` | enable / free all motors |
| `?` | status (positions, speeds, wrist pose) |
| `g lx ly rx ry lt rt btn` | controller frame from the PC bridge (sticks -1000..1000, triggers 0..1000, button bitmask) |

---

## Configuration (`config.h`)

| Setting | Meaning |
|---|---|
| `MOTORS[]` | pins and per-motor `invert` |
| `STEPS_PER_REV` | pulses per motor revolution (driver microstep setting) |
| `START_SPEED` | speed a motor can start/stop from (also the braking floor) |
| `SPEED_LIMIT` | hard cap, steps/s (max possible is 10,000 with a 20 kHz tick) |
| `DEFAULT_CRUISE`, `ACCEL` | top speed and acceleration (steps/s, steps/s^2) |
| `WRIST_RATIO` | motor pinion -> side bevel ratio (default 53/11) |
| `PITCH_MIN/MAX`, `ROLL_MIN/MAX` | soft joint limits in degrees (guesses) |
| `WRIST_MAX_DPS`, `WRIST_MOVE_DPS` | wrist speed for sticks / for home moves |
| `STICK_*`, `TRIG_*` | deadzone and expo |
| `INVERT_*_STICK` | flip a stick direction |
| `PAD_TIMEOUT_MS` | serial-path failsafe timeout |
| `SPEED_LEVELS` | D-pad speed steps |

---

## Optional: PC bridge (SDL3, Linux)

```bash
g++ gamepad_bridge.cpp -o gamepad_bridge $(pkg-config --cflags --libs sdl3)
./gamepad_bridge /dev/ttyACM0
```

Sends the controller state to the ESP32 at 50 Hz. When a Bluetooth controller is also
connected, the Bluetooth one wins. Not compiled or tested yet.

---

## Testing without hardware

```bash
g++ -std=gnu++17 -o host_test host_test.cpp && ./host_test
```

Checks: moves land on the exact step; zero-speed jog doesn't cancel a move; wrist pitch/roll
mapping and round trip; ratio stays constant during a ramp; coordinated homing finishes
together; direction reversal; step generator reaches the full 8000 steps/s.

---

## Troubleshooting

- **Button does nothing (D-pad, Start, Back):** set `#define BP_DEBUG 1` in `main.cpp`,
  press it, read the printed value, and fix `BP_DPAD_*` / `BP_MISC_*`.
- **Controller won't pair:** uncomment `BP32.forgetBluetoothKeys()` in `setup()` for one
  boot, then comment it out again. Check it's a supported model.
- **A motor spins the wrong way:** flip `invert` for it in `MOTORS[]`.
- **Wrist pitch and roll swapped:** set `WRIST_SWAP_PITCH_ROLL` to `true`.
- **Wrist pitches when you expect roll (or vice versa) but direction is right:** one wrist
  motor's `invert` is wrong.
- **Motor stalls or loses steps at speed:** lower `ACCEL`, `DEFAULT_CRUISE`, or the speed
  level; check driver current.
- **"OVERHEAT - Motor N stopped" on an unconnected driver:** the OHEAT pin must read HIGH
  when healthy (it uses the internal pull-up); wire it correctly or leave it floating.
- **Nothing on serial:** if Serial is on the native USB port, make sure no motor uses
  GPIO19/20.
