# Arm drink dispenser firmware

Two ESP32s are connected via serial to a Raspberry Pi (Viam) that acts as the brain; the microcontrollers are the muscles of the robot.
```
platformio.ini            3 envs: arm_esp, dispenser_esp, native (tests)
lib/motion/               Axis + Wrist: pure math, no pins. Shared + unit-tested.
lib/sensors/              AngleSensor (pot math) + QuadEncoder (encoder vs step-count slip). Pure, unit-tested.
lib/protocol/             Command parser + LineReader. Shared by BOTH ESPs.
src/arm/                  Arm ESP only: main.cpp, config.h (pins/tuning), StepperHW.h, EncoderHW.h
src/dispenser/            Dispenser ESP only: main.cpp
test/test_motion/         `pio test -e native` (runs on your laptop)
pi/                       Host-side scripts (your laptop now, the Pi later). Never flashed.
  gamepad_bridge.py       Xbox controller -> text commands -> ESPs
  serial_repl.py          Type commands by hand (stand-in for Viam)
  test_bridge_mapping.py  Tests for the controller mapping (no hardware needed)
```

## First bring-up (do these in order, motors unpowered first)
1. `pio test -e native`: should be all green before you touch hardware.
2. Edit `src/arm/config.h`: pins, `stepsPerUnit`, limits, pulse timing. Everything marked TODO is a placeholder.
3. `pio run -e arm_esp -t upload`, then `pio device monitor`. Type `ID?` -> `ID arm`.
4. Power the drivers, type `EN 1`, then `SPEED 0.2` and `JOG SH 0.3` (repeat it, a jog expires after 250 ms; or use `pi/serial_repl.py` and `jog SH 0.3 2`).
5. Tune one axis at a time. Verify direction (flip `invertDir`), then steps/unit by commanding `MOVE` and measuring.

## Using the Xbox controller (Ubuntu or macOS)
```
pip install pygame pyserial
python3 pi/controller_bridge.py --monitor      # 1. is it seen? do buttons/sticks/signs look right?
python3 pi/controller_bridge.py --dry-run      # 2. prints the commands it WOULD send
python3 pi/controller_bridge.py --auto         # 3. finds both ESPs by asking "ID?" (opening a port resets the ESP, ~3 s each)
python3 pi/controller_bridge.py --arm /dev/ttyUSB0 --dispenser /dev/ttyUSB1    # or name the ports
```
- Wired USB first; Bluetooth once that works. Newer Xbox controllers (One S and later) support Bluetooth. Older ones need a cable or the Xbox wireless dongle.
- Close the PlatformIO monitor first. One program per serial port.
- **Ubuntu:** serial permission = `sudo usermod -aG dialout $USER`, then log out and back in. Pair Bluetooth in Settings, or `bluetoothctl`.
- **macOS:** ports look like `/dev/cu.usbserial-*` (use `--auto` and you don't have to care). Pair in System Settings > Bluetooth. If the Guide button never registers, macOS is probably swallowing it; change the valve-toggle line in `Mapper.update` to another button.
- Safety: the bridge streams jogs at 25 Hz (firmware stops a jog after 250 ms of silence), pings the dispenser every 0.3 s (it closes valves after 1 s of silence), and sends STOP + CLOSEALL if the controller disconnects or you quit.
- After B, motion inputs are ignored until every stick/trigger is back at neutral. Prevents "I hit stop but was still holding the trigger".
- Direction wrong on an axis? Flip its entry in `SIGN` at the top of the script.

## Base encoder (BEI MX212-38-500)
Position feedback for the base. The encoder rides on the base motor's rear shaft and reports to the Arm ESP; the TB6600 never sees it. It moves nothing. It only adds two fields to the end of every `STAT` line:

- `enc=<counts>`: raw quadrature counts since boot (2000 per motor rev).
- `slip=<deg>`: base degrees between where the step pulses say the shaft is and where the encoder says it is. About 0 means no lost steps. `nan` until `BASE_STEPS_PER_MOTOR_REV` is set.

| Encoder connector pin | Signal | Goes to |
|---|---|---|
| 2 | +5 V | 5 V rail |
| 3 | GND | ESP GND |
| 1 | A | GPIO 3 (`PIN_BASE_ENC_A`), through a level shifter |
| 8 | B | GPIO 8 (`PIN_BASE_ENC_B`), through a level shifter |

The outputs are 5 V TTL and the ESP32-S3 is not 5 V tolerant, so run A and B through a 5 V-tolerant buffer powered from 3.3 V (for example a 74LVC2G17). Keep the cable away from the stepper wires, and take GND from the ESP side, not the motor supply.

Bring-up:
1. Set `BASE_STEPS_PER_MOTOR_REV` in `config.h` (200 x the TB6600 microstep setting), then upload.
2. `EN 1`, `JOG BASE 0.3`. `enc` should climb and `slip` should stay near 0. If `enc` falls, set `BASE_ENC_INVERT = true` or swap A and B.
3. `slip` jumps if you turn the base by hand with the drivers off, or cut only the motor supply. Reset the ESP to zero both counters.

## Behaviours worth knowing
- Boots **disabled**. Nothing moves until `EN 1`.
- `JOG` is a *velocity* command (-1..1 of that axis's max speed), not acceleration. Acceleration is `accel` in `config.h`.
- Speed has two layers: `SPEED <0..1>` is the master (D-pad), `SPEED <axis> <0..1>` is one axis's own trim, and an axis runs at maxSpeed x master x trim. `ACCEL <axis> <0.05..1>` scales that axis's `accel`; it is refused with `ERR axis moving` while the axis moves, because the soft-limit braking distance depends on it. Both are reported in `STAT` as `aspd=` and `acc=` (SH,EL,BASE,PITCH,ROLL) and reset to 1.0 on reboot.
- `JOG` must be refreshed (the Pi streams it). Silence for 250 ms = that axis stops.
- A `JOG x 0` from an idle stick does not cancel a `MOVE` preset; a real push does.
- Soft limits are checked against HOME. `ZERO` (Y button) shifts the user's zero but never the limits.
- Until you add limit switches, **home = wherever the arm is at power-up.** Steppers are open-loop; if one stalls, positions drift.
- `STOP` halts motion; whether it also releases the motors is `STOP_DISABLES_DRIVERS` in config.h.
- Dispenser closes every valve if the Pi is silent for 1 s while a valve is open. Keep sending `PING`.

# Controls

What every controller input and dashboard button does, and where it is configured. Current as of Dec 14, 2026. Checked against the code and a mock dashboard, not on the real arm.

## Xbox controller

Actions are set in `gripper-serial-module/src/models/mapper.py` (`Mapper.update`). Viam button names are translated in `padhub.py` (`BUTTONS`, `pad_from_events`).

| Input | Action |
|---|---|
| LT / RT | Jog shoulder / elbow (analog) |
| LB / RB + trigger | Reverse that joint (a bumper alone does nothing) |
| Right stick left/right | Rotate base |
| Left stick up/down | Wrist pitch |
| Left stick left/right | Wrist roll |
| D-pad up/down | Speed ±10%, starts at 50%, range 10–100% |
| D-pad left/right | Claw servo, hold to move (left lowers the angle, right raises it) |
| Start | Enable / disable motors |
| A | Set wrist home at the current position (does not move) |
| Y | Set wrist zero here; twice within 0.5 s resets zero to home |
| B | Stop arm and close valves; sticks, triggers and claw are ignored until released |
| X | Close any open valve and select the next one |
| Guide | Open/close the selected valve (no time limit) |
| Back | Write status to the Viam log |

Notes:

- **Start** follows the state the arm ESP reports. With no fresh telemetry it sends *disable*.
- **Claw** speed is `CLAW_RATE_DPS` (60°/s). To swap directions, set `SIGN["CLAW"] = -1` in `mapper.py`.
- The claw moves even when motors are disabled, because the firmware does not gate the servo.
- `gripper-firmware/pi/controller_bridge.py` (laptop tool) has its own mapping and still has the old Start and no claw control.

## Dashboard

Layout is in `gripper-dashboard-v2/index.html`, behavior in `src/main.ts`.

| Control | Action |
|---|---|
| STOP (or Esc) | Stop arm, close valves, pause the gamepads |
| Resume gamepads | Un-pause the gamepads |
| Enable / Disable | Allow or block motion |
| Speed, all motors | Set the master speed (on release). The Xbox D-pad moves this one |
| Tea / Juice / Water | Timed pour, default 2 s, max 10 s |
| Jog − / + | Move an axis while held |
| Jog power | Scale dashboard jogs only (default 20%) |
| Motor Speed (under each jog row) | That motor's own speed, 0–100%, on top of the master speed (on release). Applies to jogs, presets and the Xbox controller |
| Motor Accel (under each jog row) | How hard that motor ramps up and brakes, 5–100% of its `config.h` accel (on release). Refused while that motor is moving |
| Reset all motors to 100% | Two clicks. Sets every motor's Speed and Accel back to 100% |
| Claw slider | 0–180°, sent on release; follows D-pad moves |
| Set wrist home here | Two clicks. Same as A; also moves the ±45° wrist limits |
| Set wrist zero here | Same as Y |
| Reset zero to home | Same as Y twice |
| Save current pose | Reset wrist zero to home, then save all five axis positions and the claw angle |
| Go (preset) | Reset wrist zero to home, then move all axes at once; claw too if the box is ticked |
| Delete (preset) | Two clicks |
| Capture pose | Record a pot reading with your measured angle (deg) and actuator length (mm, optional) |
| Status | Show pot calibration and live readings |
| Preview sync | Show the position correction without applying it |
| Apply sync | Two clicks. Correct the selected joint's position; "force" skips the 10 mm cap |
| config.h snippet | Show pot calibration lines to paste into firmware |
| Clear joint | Two clicks. Delete all calibration points for the selected joint |

### Presets

- Stored in the browser, so another device or browser will not see them.
- Positions are relative to home, which is wherever the arm was at power-up. Power up in the same pose, or pot sync the shoulder and elbow first. Base and wrist have no sensor.
- Pressing home (A or the button) after saving changes what the wrist positions mean.
- The base has no limit and returns by the same number of degrees it turned, so watch the cables.
- Motors must be enabled. STOP cancels a preset in progress.

See `gripper-firmware/CALIBRATION.md` for the calibration procedure.

## Where else settings live

| Setting | File |
|---|---|
| Speeds, soft limits, pins, motor direction | `gripper-firmware/src/arm/config.h` |
| Per-motor top speed (`maxSpeed`) and acceleration (`accel`); the sliders scale these, 100% = the config value | `gripper-firmware/src/arm/config.h` |
| Valve pins and watchdog | `gripper-firmware/src/dispenser/main.cpp` |
| Command names (`do_command`) | `gripper-serial-module/src/models/dispatch.py` |

## Known issues

- After a dashboard STOP, Xbox B does nothing until **Resume gamepads** is pressed.
- B does not override a held dashboard jog; the jog restarts it.
- Resume can cause immediate motion if a trigger or stick is held.
- Disable and STOP cannot cut motor power: no enable pins are wired (`255` in `config.h`).
- The speed slider shows 30% at load while the firmware starts at 50%; D-pad and slider do not sync.
- Per-motor Speed and Accel live only in the arm ESP's RAM: a reboot or reconnect puts them back to 100%. The sliders follow the firmware's telemetry, so they show what is really set.
- Old arm firmware does not report per-motor values; the sliders stay disabled and a note says to reflash.
- After a dashboard STOP, Guide may need two presses.
- `config.h` uses GPIO 20 for elbow direction, a USB pin its own comment says to avoid.
- X and Y may be swapped on Linux; verify before relying on them.

This is software control only. It is not an emergency stop.

## Testing without moving anything

1. Send `{"command":"set_dry_run","value":true}` to `teleop`.
2. Press a few inputs, then send `{"command":"status"}` and check `recent_commands` (last 10).
3. Dry run covers the gamepads only. For the dashboard, open it with `?mock` and watch the browser console.

# Shoulder and elbow calibration

Calibrates two things: how many motor steps make 1 mm (`stepsPerUnit`), and what each joint pot reads at known actuator positions.

The motors are open-loop. The firmware counts pulses sent, not motion, so a stall goes unnoticed until a pot sync corrects the count.

## Conventions

| Term | Meaning |
|---|---|
| `mm` | Actuator extension from **fully retracted** (current length minus retracted length) |
| Positive direction | Extend |
| Shoulder `deg` | Upper arm angle from the ground |
| Elbow `deg` | Forearm angle minus shoulder angle (firmware adds the two to get the forearm angle) |

## Safety

- The dashboard STOP is software, not an emergency stop. Keep a hand near the power switch.
- Support the arm so it cannot fall.
- Until the limits are updated (step 5), nothing stops an actuator from driving into its end stop.
- Only one program can use the ESP's serial port. Close the monitor before the Viam module connects.
- Reconnecting resets the ESP: position returns to 0 and drivers are disabled.

## Where things are

| File | Lines | Contents |
|---|---|---|
| `src/arm/config.h` | 18-19 | Shoulder and elbow pins, `invertDir` |
| `src/arm/config.h` | 30-31 | Pot angle calibration |
| `src/arm/config.h` | 55-56 | Shoulder `stepsPerUnit` and limits |
| `src/arm/config.h` | 61-62 | Elbow `stepsPerUnit` and limits |
| `lib/motion/Axis.cpp` | 105-108 | Step counting (no edits needed) |

Line numbers are as of 2026-12-14.

## 0. Before the arm is assembled

- [ ] `pio test -e native` passes (in `gripper-firmware`)
- [ ] `python3 -m unittest discover -s tests -v` passes (in `gripper-serial-module`)
- [ ] Pots wired: VCC to 3V3, GND to GND, shoulder OUT to GPIO 1, elbow OUT to GPIO 2
- [ ] Each pot reads smoothly when turned by hand (`python3 pi/pot_watch.py <port>`)
- [ ] A measured 90 degree turn changes the reading by roughly 900 mV
- [ ] `pot_status` works from the Viam CONTROL tab

When mounting the pots:

- Clock each pot so the middle of the joint's travel reads about 1650 mV.
- Fix body and shaft rigidly. Any slip invalidates the calibration.
- Route pot wires away from stepper wires.

## 1. Steps per mm

Can be done on a bare actuator. Set the driver's full/half step (F/H) switch first and do not change it afterwards. Start mid-stroke.

```
pio device monitor -e arm_esp
```

Status lines scroll constantly; typing still works.

1. `EN 1`
2. `SPEED 0.2` (1 mm/s)
3. `MOVE EL 1` to take up slack. It must extend. If it retracts, flip `invertDir` (line 19 elbow, line 18 shoulder), re-upload, restart.
4. Measure pin to pin: L0.
5. `MOVE EL 3`, measure: L1. Commanded 2 mm.
6. If sensible, `MOVE EL 13`, measure: L2. Commanded 10 mm from L1.
7. New value = old value x commanded / measured.
8. Edit line 61 (elbow) or 55 (shoulder), then `pio run -e arm_esp -t upload`.
9. Repeat a 10 mm move to confirm.

Use `SH` for the shoulder.

## 2. Capture pot poses

1. Retract both actuators fully. Connect the ESP to the Pi and close any monitor.
2. Record each retracted length, pin to pin.
3. In the Viam CONTROL tab, on `arm-esp`, send `{"command":"pot_status"}`. Check `pot_ok` is true.
4. Move to 4-5 poses across the range using the dashboard or Xbox controller. Always arrive while extending. Do not go below retracted.
5. At each pose, hold still, measure `mm` and `deg`, and send:

```json
{"command":"pot_capture","joint":"EL","deg":30,"mm":40}
```

| Joint | Pose | mm | deg | returned mv |
|---|---|---|---|---|
| | | | | |

6. Run `pot_status`. Expect `ready_for_sync: true`, `mv` changing steadily with `mm`, and `fit_error_deg` within about 2.

`{"command":"pot_clear","joint":"EL"}` removes **all** points for that joint.

## 3. Sync

1. Dry run (changes nothing):

```json
{"command":"pot_sync","joint":"EL","dry_run":true,"force":true}
```

2. Compare `target_mm` with your own measurement. If they disagree, do not apply.
3. Apply:

```json
{"command":"pot_sync","joint":"EL","force":true}
```

`force` skips the 10 mm safety cap, which a first sync after power-up can exceed.

## 4. Fix displayed angles

1. `{"command":"pot_snippet"}`
2. Replace lines 30-31 of `config.h` with the output and upload.

## 5. Set real limits

1. In `config.h` lines 56 and 62, set `minPos = 0` and `maxPos = <stroke in mm>`.
2. Upload.

From now on, **sync before moving**: power up, dry run, sync, then enable. Before the sync the firmware thinks it is at 0 and will refuse to retract.

## Troubleshooting

| Message or symptom | Check |
|---|---|
| `no fresh telemetry from the arm ESP` | USB cable, `status` on `arm-esp` |
| `pot reads at/near a rail` | Wiring, or pot clocking on the joint |
| `pot moved N mV during capture` | Hold the joint still; look for a loose wire or mount |
| `outside the calibrated poses` | Capture a pose nearer the end of travel |
| `unknown arm command 'pot_capture'` | The Pi is running an older module version |

Calibration is saved on the Pi as `pot-calibration.json` in the module data folder. Redo it if a pot is remounted.