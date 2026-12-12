# gripper-serial-module

A Python Viam module (`the-grippers:gripper-serial-module`) that connects the Raspberry Pi to the two ESP32-S3 boards over USB serial and lets Viam control them.

| Resource | Model | What it does |
|---|---|---|
| `arm-esp` | `serial-bridge` (role `arm`) | Sends motion commands to the arm and reads its status |
| `dispenser-esp` | `serial-bridge` (role `dispenser`) | Opens and closes the drink valves (tea, juice, water) |
| `teleop` | `teleop` | Drives both boards from the Xbox or web gamepad; the last input wins |

## Setup (once)
Install the [Viam CLI](https://docs.viam.com/cli/), then run `viam login` with an account in **The Grippers** org.
Run the commands below from this folder.

## Reload (testing your changes)
```bash
viam module reload --part-id=<part-id>
```
This builds in the cloud and runs the result on the machine. Copy the part ID from the machine's page in Viam.
Cloud builds need a `build` section in `meta.json`.

**Stop the arm and keep clear before reloading.**

## Upload (releasing a version)
```bash
tar -czf module.tar.gz meta.json run.sh requirements.txt src
viam module upload --version=<new-version> --platform=linux/arm64 --upload=module.tar.gz
```

## Update
1. Edit the code (and `meta.json` if you add or change a model).
2. Test with reload.
3. Upload with a higher version number. Version numbers can't be reused.

Machines that track the latest version update on their own within a few minutes.
Check the **LOGS** tab if something doesn't come up.