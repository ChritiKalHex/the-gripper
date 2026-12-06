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

## Assumptions
- Boards: ESP32-S3 N16R8 (confirmed). The `[esp32_common]` section in platformio.ini overrides flash size, partition table and `memory_type = qio_opi` for it.
- Serial link: use the devkit's **UART** USB-C port (the one with the USB-serial chip), not the one labelled USB. `Serial` is UART0 on that port. To use the native USB port instead you'd need `-DARDUINO_USB_CDC_ON_BOOT=1` and the port renumbers on reset.
- Step generation is software-timed in `loop()` (no stepper library). If you later hear jitter at high speeds, swap `StepperHW::pulse` for a hardware-timed library; nothing above it changes.
- A = "set wrist home here", Y = "set zero here", Y twice = "zero back to home". If you meant A to *drive* the wrist home, that's `MOVE PITCH 0` + `MOVE ROLL 0` on the Pi side.

## Not yet done
- Limit-switch homing for shoulder/elbow
- Raising the baud rate (115200 is plenty for 20 Hz status; 921600 is a one-line change on both sides)
- The Viam module (wrap `pi/serial_repl.py`'s send/receive, stable port names via `/dev/serial/by-id/`)