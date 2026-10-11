# route_publisher

Loads a GNSS route csv (WKT `POINT (lon lat)` column), converts it to the map frame and sends it to Nav2. Provides a PySide6 GUI and a CUI with the same features: **FileSelect**, **NaviStart**, **NaviStop**. Both UIs share the same node, config and route logic.

## Build

```bash
colcon build --packages-select route_publisher --symlink-install
source install/setup.bash
```

## Run

All parameters are read from the config file (default: the installed `config/route_publisher.yaml`). There is no launch file.

```bash
ros2 run route_publisher route_publisher_gui --config <path>/route_publisher.yaml
ros2 run route_publisher route_publisher_cui --config <path>/route_publisher.yaml
```

Options (both): `--config <yaml>`, `--route-dir <dir>` (overrides `route_dir`).
CUI only: `--route <file|path>` (select at start), `--mode to_pose|through_poses`.

### GUI

FileSelect opens a file dialog (starting in `route_dir`), NaviStart / NaviStop control the navigation, the radio buttons select TO POSE or THROUGH POSES, and the bottom label shows the status.

### CUI

An interactive prompt:

| Command | Action |
| --- | --- |
| `f [number\|name\|path]` | FileSelect: lists the csv files in `route_dir` and selects one |
| `m` | toggle the navigation mode (to_pose / through_poses) |
| `s` | NaviStart |
| `x` | NaviStop |
| `h` / `q` | help / quit |

## Config (`config/route_publisher.yaml`)

| Key | Meaning |
| --- | --- |
| `route_dir` | Directory of route csv files. A relative path is resolved from the package top directory (`src/route_publisher`), then from the installed share directory |
| `use_sim_time` | Use simulation time |
| `frames.utm_frame` / `map_frame` / `pose_frame` | Frame of the route points / frame to transform into (`lookup_transform` target) / frame of the published poses |
| `navigation.path_trim_radius` | Skip the route start inside this radius around the robot [m] |
| `navigation.reach_range_to_pose` | TO POSE: switch to the next pose below this remaining distance [m] |
| `navigation.reach_range_through_poses` | THROUGH POSES: resend the route below this remaining distance [m] |
| `navigation.max_route_distance` | Route length sent at once [m] (negative: unlimited) |
| `navigation.tf_timeout_sec` | Wait for the transform at NaviStart [s] |
| `topics.*` | `route` (published Path), `odometry` (subscribed), Nav2 action names |

## Structure

- `config.py`, `route_file.py`, `route_geometry.py`: Qt/ROS independent logic
- `route_publisher.py`: `RoutePublisher` node (Nav2 handling, UI independent, reports through `status_callback`)
- `ros_io.py`: rclpy init and spin thread
- `cui.py`, `gui.py`: the two front ends

## Tests

```bash
cd src/route_publisher
PYTHONPATH=. python3 -m pytest test/test_route_geometry.py test/test_route_file.py test/test_cui.py
```
