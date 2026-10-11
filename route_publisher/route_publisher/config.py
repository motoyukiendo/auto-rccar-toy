from dataclasses import dataclass
import os

import yaml


MODE_TO_POSE = 1
MODE_THROUGH_POSES = 2
MODE_NAMES = {MODE_TO_POSE: 'to_pose', MODE_THROUGH_POSES: 'through_poses'}


@dataclass(frozen=True)
class Config:
    route_dir: str
    use_sim_time: bool
    utm_frame: str
    map_frame: str
    pose_frame: str
    path_trim_radius: float
    reach_range_to_pose: float
    reach_range_through_poses: float
    max_route_distance: float
    tf_timeout_sec: float
    route_topic: str
    odom_topic: str
    to_pose_action: str
    through_poses_action: str


# Package top directory of the source tree. realpath follows the colcon --symlink-install links back to src/.
PACKAGE_ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def resolve_path(path, base_dir=PACKAGE_ROOT):
    path = os.path.expanduser(path)
    if os.path.isabs(path):
        return path
    return os.path.normpath(os.path.join(base_dir, path))


def resolve_route_dir(path):
    """Relative paths are looked up in the source tree first, then in the installed share dir."""
    resolved = resolve_path(path)
    if os.path.isabs(os.path.expanduser(path)) or os.path.isdir(resolved):
        return resolved
    try:
        from ament_index_python.packages import get_package_share_directory
        return resolve_path(path, get_package_share_directory('route_publisher'))
    except Exception:
        return resolved


def parse_mode(value):
    """Accept a mode id (1, 2) or name ('to_pose', 'through_poses')."""
    text = str(value).strip().lower().replace('-', '_').replace(' ', '_')
    for mode, name in MODE_NAMES.items():
        if text in (str(mode), name):
            return mode
    raise ValueError(f'unknown navigation mode: {value} (use to_pose or through_poses)')


def config_from_dict(data):
    frames = data.get('frames') or {}
    nav = data.get('navigation') or {}
    topics = data.get('topics') or {}
    cfg = Config(
        route_dir=resolve_route_dir(str(data.get('route_dir', 'route'))),
        use_sim_time=bool(data.get('use_sim_time', False)),
        utm_frame=str(frames.get('utm_frame', 'utm')),
        map_frame=str(frames.get('map_frame', 'map')),
        pose_frame=str(frames.get('pose_frame', 'map')),
        path_trim_radius=float(nav.get('path_trim_radius', 2.0)),
        reach_range_to_pose=float(nav.get('reach_range_to_pose', 1.0)),
        reach_range_through_poses=float(nav.get('reach_range_through_poses', 10.0)),
        max_route_distance=float(nav.get('max_route_distance', 30.0)),
        tf_timeout_sec=float(nav.get('tf_timeout_sec', 10.0)),
        route_topic=str(topics.get('route', 'route')),
        odom_topic=str(topics.get('odometry', 'odometry/global')),
        to_pose_action=str(topics.get('navigate_to_pose', 'navigate_to_pose')),
        through_poses_action=str(topics.get('navigate_through_poses', 'navigate_through_poses')),
    )
    validate(cfg)
    return cfg


def validate(cfg):
    for name in ('utm_frame', 'map_frame', 'pose_frame'):
        if not getattr(cfg, name):
            raise ValueError(f'frames.{name} must not be empty')
    if cfg.path_trim_radius <= 0.0:
        raise ValueError('navigation.path_trim_radius must be > 0')
    if cfg.reach_range_to_pose <= 0.0 or cfg.reach_range_through_poses <= 0.0:
        raise ValueError('navigation.reach_range_* must be > 0')
    if cfg.tf_timeout_sec <= 0.0:
        raise ValueError('navigation.tf_timeout_sec must be > 0')


def load_config(path, route_dir=None):
    with open(path, 'r', encoding='utf-8') as f:
        data = yaml.safe_load(f) or {}
    if route_dir is not None:
        # A route_dir given on the command line is relative to the current directory.
        data['route_dir'] = os.path.abspath(os.path.expanduser(route_dir))
    return config_from_dict(data)


def default_config_path():
    """Installed share config if available, otherwise the source tree config."""
    try:
        from ament_index_python.packages import get_package_share_directory
        return os.path.join(get_package_share_directory('route_publisher'),
                            'config', 'route_publisher.yaml')
    except Exception:
        return os.path.join(PACKAGE_ROOT, 'config', 'route_publisher.yaml')
