# gripper-serial-module

A Python Viam module (`the-grippers:gripper-serial-module`) that connects the Raspberry Pi to the two ESP32-S3 boards over USB serial and lets Viam control them.

| Resource | Model | What it does |
|---|---|---|
| `arm-esp` | `serial-bridge` (role `arm`) | Sends motion commands to the arm and reads its status |
| `dispenser-esp` | `serial-bridge` (role `dispenser`) | Opens and closes the drink valves (tea, juice, water) |
| `teleop` | `teleop` | Drives both boards from the Xbox or web gamepad; the last input wins |
| `vision` | `apriltag-vision` | Finds AprilTags with the USB camera on the claw and can move the arm to one |

## AprilTag vision
Add this component on the machine's CONFIGURE tab. It shows video and tag distances right away:
```json
{
  "name": "vision",
  "api": "rdk:component:generic",
  "model": "the-grippers:gripper-serial-module:apriltag-vision",
  "attributes": { "arm": "arm-esp", "tag_size_mm": 23.8 }
}
```
Tags are `tag36h11`; `tag_size_mm` is the side of the black square. Don't also add the camera as a Viam `webcam`, since only one program can open it.

Moving to a tag stays locked until these are measured and added to `attributes` (reference pose = the pose the CAD points are taken in):

| Attribute | What to measure |
|---|---|
| `camera_to_claw_mm` | `{"right": , "down": , "forward": }` from the lens to the claw's grip point, along the camera's axes |
| `tip_to_claw_mm` | How far the grip point sticks out past the arm tip, with the claw level |
| `p`, `b`, `y0`, `x0`, `m2`, `z_end`, `tip` | `[x, y]` in mm, read off the current CAD from the side, all in one pose (see below) |
| `reference_pos` | `{"SH": , "EL": }` the firmware's `pos` values when the arm is in the reference pose |
| `base_sign` | `1` if Jog Base + turns the arm toward the camera's right, else `-1` |
| `pitch_sign` | `1` if Jog Wrist pitch + tilts the claw up, else `-1` |

The CAD points, with x measured out from the base's turning axis and y up: `p` shoulder pivot (top axle of the triangle), `b` lower pivot of the shoulder actuator, `y0` where that actuator meets the upper arm, `x0` elbow pivot, `m2` motor end of the elbow actuator, `z_end` where it meets the forearm, `tip` the arm tip. Don't copy them from `move_to_position.py`: those don't match the current CAD.

Optional: `camera` (`/dev/video0` style path), `standoff_mm` (default 50, stops short of the tag), `limits` (default `{"SH": [-100, 100], "EL": [-100, 100], "PITCH": [-45, 45]}`; keep them the same as the firmware's `config.h`).

Before planning a move, the claw must be level, not rolled, and pointing straight out from the base. Planning resets the wrist zero to home, the same as presets do. The move has no obstacle avoidance.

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