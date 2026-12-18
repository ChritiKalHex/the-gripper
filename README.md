# The Gripper

The Gripper is a drink-making robot arm. It is our final project for Principles of Integrated Engineering (PIE) at Olin College of Engineering, Fall 2026.

The arm has a rotating base, a shoulder and elbow driven by linear actuators, a differential wrist, and a claw for holding a cup. A Raspberry Pi talks to two ESP32-S3 boards, one for the arm and one for the drink dispenser. We control it with an Xbox controller and a web dashboard built on Viam.

At the end of the project, the base, shoulder, and elbow worked. The wrist only partly worked and the claw did not, because of wiring issues, so the arm did not complete the full drink-making task.

Project website: https://chritikalhex.github.io/the-gripper/

## What's in this repo

| Folder | Contents |
|---|---|
| [Robotic Arm and Dispencer Code/gripper-firmware](Code/Robotic%20Arm%20and%20Dispencer%20Code/gripper-firmware) | ESP32 firmware for the arm and dispenser, plus test scripts |
| [Robotic Arm and Dispencer Code/gripper-serial-module](Code/Robotic%20Arm%20and%20Dispencer%20Code/gripper-serial-module) | Viam module that connects the Raspberry Pi to both ESP32s |
| [Robotic Arm and Dispencer Code/gripper-dashboard-v2](Code/Robotic%20Arm%20and%20Dispencer%20Code/gripper-dashboard-v2) | Web dashboard |
| [Glove Controller Code](Code/Glove%20Controller%20Code) | Our first control idea, a sensor glove. Not used in the final design |
| [Hardware](Hardware) | KiCad schematics and symbols |
| [docs](docs) | Project website and [bill of materials](docs/bom.md) |

Setup instructions are in the README inside each code folder.

## Credit

The wrist is based on [3DPDiffWrist by tiago](https://doi.org/10.5281/zenodo.23287814), licensed CC BY-SA 4.0.
