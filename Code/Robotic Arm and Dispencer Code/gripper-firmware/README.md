# Arm drink dispenser firmware

Two ESP32s are connected via serial to a Raspberry Pi (Viam) that acts as the brain; the microcontrollers are the muscles of the robot.
```
platformio.ini            3 envs: arm_esp, dispenser_esp, native (tests)
lib/motion/               Axis + Wrist: pure math, no pins. Shared + unit-tested.
lib/protocol/             Command parser + LineReader. Shared by BOTH ESPs.
src/arm/                  Arm ESP only: main.cpp, config.h (pins/tuning), StepperHW.h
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

## Behaviours worth knowing
- Boots **disabled**. Nothing moves until `EN 1`.
- `JOG` must be refreshed (the Pi streams it). Silence for 250 ms = that axis stops.
- A `JOG x 0` from an idle stick does not cancel a `MOVE` preset; a real push does.
- Soft limits are checked against HOME. `ZERO` (Y button) shifts the user's zero but never the limits.
- Until you add limit switches, **home = wherever the arm is at power-up.** Steppers are open-loop; if one stalls, positions drift.
- `STOP` halts motion; whether it also releases the motors is `STOP_DISABLES_DRIVERS` in config.h.
- Dispenser closes every valve if the Pi is silent for 1 s while a valve is open. Keep sending `PING`.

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