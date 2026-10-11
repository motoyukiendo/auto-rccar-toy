from dataclasses import dataclass, replace
import os

import yaml


@dataclass(frozen=True)
class Config:
    datum: tuple
    map_origin: tuple
    gnss_topic: str
    require_rtk_fixed: bool
    rtk_fixed_status: int
    fix_timeout_sec: float
    fix_max_age_sec: float
    stop_settle_sec: float
    distance_m: float
    forward_speed: float
    min_move_m: float
    timeout_sec: float
    cmd_vel_topic: str
    cmd_rate_hz: float
    overwrite_config: bool
    yaml_path: str
    txt_path: str
    output_dir: str


# Package top directory of the source tree. realpath follows the colcon --symlink-install links back to src/.
PACKAGE_ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def resolve_output_path(path, base_dir=PACKAGE_ROOT):
    if os.path.isabs(path):
        return path
    return os.path.normpath(os.path.join(base_dir, path))


def config_from_dict(data):
    gnss = data.get('gnss', {})
    motion = data.get('motion', {})
    output = data.get('output', {})
    cfg = Config(
        datum=tuple(float(v) for v in data['datum']),
        map_origin=tuple(float(v) for v in data.get('map_origin', [0.0, 0.0])),
        gnss_topic=str(gnss.get('topic', '/gnss/fix')),
        require_rtk_fixed=bool(gnss.get('require_rtk_fixed', True)),
        rtk_fixed_status=int(gnss.get('rtk_fixed_status', 2)),
        fix_timeout_sec=float(gnss.get('fix_timeout_sec', 10.0)),
        fix_max_age_sec=float(gnss.get('fix_max_age_sec', 2.0)),
        stop_settle_sec=float(gnss.get('stop_settle_sec', 5.0)),
        distance_m=float(motion.get('distance_m', 0.3)),
        forward_speed=float(motion.get('forward_speed', 0.1)),
        min_move_m=float(motion.get('min_move_m', 0.1)),
        timeout_sec=float(motion.get('timeout_sec', 30.0)),
        cmd_vel_topic=str(motion.get('cmd_vel_topic', '/cmd_vel')),
        cmd_rate_hz=float(motion.get('cmd_rate_hz', 10.0)),
        overwrite_config=bool(output.get('overwrite_config', True)),
        yaml_path=resolve_output_path(str(output.get('yaml_path', 'output/rccar_initial_pose.yaml'))),
        txt_path=resolve_output_path(str(output.get('txt_path', 'output/initial_pose_result.txt'))),
        output_dir=resolve_output_path(str(output.get('output_dir', 'output'))),
    )
    validate(cfg)
    return cfg


def validate(cfg):
    if len(cfg.datum) != 3:
        raise ValueError('datum must be [lat, lon, alt]')
    if len(cfg.map_origin) != 2:
        raise ValueError('map_origin must be [x, y]')
    if cfg.distance_m <= 0.0:
        raise ValueError('motion.distance_m must be > 0')
    if not 0.0 < cfg.forward_speed <= 1.0:
        raise ValueError('motion.forward_speed must be in (0, 1]')
    if cfg.min_move_m <= 0.0 or cfg.min_move_m > cfg.distance_m:
        raise ValueError('motion.min_move_m must be in (0, distance_m]')
    if cfg.cmd_rate_hz <= 0.0:
        raise ValueError('motion.cmd_rate_hz must be > 0')
    if cfg.stop_settle_sec < 0.0:
        raise ValueError('gnss.stop_settle_sec must be >= 0')
    if cfg.fix_timeout_sec <= 0.0 or cfg.fix_max_age_sec <= 0.0 or cfg.timeout_sec <= 0.0:
        raise ValueError('timeouts must be > 0')


def load_config(path, overrides=None):
    with open(path, 'r', encoding='utf-8') as f:
        data = yaml.safe_load(f) or {}
    cfg = config_from_dict(data)
    if overrides:
        cfg = with_overrides(cfg, **overrides)
    return cfg


def with_overrides(cfg, distance_m=None, forward_speed=None):
    changes = {}
    if distance_m is not None:
        changes['distance_m'] = float(distance_m)
    if forward_speed is not None:
        changes['forward_speed'] = float(forward_speed)
    new = replace(cfg, **changes)
    validate(new)
    return new


def default_config_path():
    """Installed share config if available, otherwise the source tree config."""
    try:
        from ament_index_python.packages import get_package_share_directory
        return os.path.join(get_package_share_directory('initial_pose_tool'),
                            'config', 'initial_pose_tool.yaml')
    except Exception:
        here = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(os.path.dirname(here), 'config', 'initial_pose_tool.yaml')
