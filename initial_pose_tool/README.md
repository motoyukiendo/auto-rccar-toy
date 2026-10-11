# initial_pose_tool

Initial pose tool for the RC car. It drives straight for a configured distance (default 0.3 m), measures the GNSS displacement from start to stop, and computes the heading (East = 0°, counter-clockwise positive). The result is written to a yaml in the `initial_pose_rpy` / `initial_pose_xyz` format and to a txt report.

## Build

```bash
cd ~/mnt/ai_implement_ws
colcon build --packages-select initial_pose_tool --symlink-install
source install/setup.bash
```

## Run

Relative output paths are resolved from the package top directory, not from the current directory.

```bash
ros2 run initial_pose_tool initial_pose_cui --config <path>/initial_pose_tool.yaml
ros2 run initial_pose_tool initial_pose_gui --config <path>/initial_pose_tool.yaml
```

- CUI: press Enter to start, Ctrl+C to cancel. `--distance` and `--speed` override the config.
- GUI (PySide6, English UI): set distance and speed, then Start / Stop.

## Config (`config/initial_pose_tool.yaml`)

| Key | Meaning |
| --- | --- |
| `datum` | GNSS origin of the SLAM map `[lat, lon, alt]` |
| `map_origin` | Map origin in local ENU metres relative to datum `[x, y]` |
| `gnss.topic` | GNSS topic (`/gnss/fix`) |
| `gnss.require_rtk_fixed` | Only use fixes with RTK fixed status |
| `gnss.rtk_fixed_status` | `NavSatStatus.status` value that means RTK fixed (default 2) |
| `gnss.stop_settle_sec` | Wait after stopping before the single stop GNSS sample (default 5.0) |
| `motion.distance_m` | Straight distance (default 0.3) |
| `motion.forward_speed` | Forward speed in m/s (default 0.1) |
| `motion.cmd_vel_topic` | Output topic for straight drive (`/cmd_vel`) |
| `output.overwrite_config` | `true`: overwrite `yaml_path`. `false`: write `<output_dir>/<stem>_<timestamp>.yaml` |
| `output.yaml_path`, `output.txt_path`, `output.output_dir` | Output locations. Relative paths are resolved from the package top directory (`src/initial_pose_tool`). Absolute paths are used as they are. |

## Output

- yaml: `initial_pose_xyz` is the stop position minus `map_origin` (z = 0.0). `initial_pose_rpy` is `[0.0, 0.0, yaw_rad]`.
- txt: start and stop GNSS and local coordinates, yaw in deg and rad, and the full previous yaml content (all keys) as a backup. Each run appends to the txt file instead of overwriting it.

## Tests

```bash
cd src/initial_pose_tool
PYTHONPATH=. python3 -m pytest test
```
