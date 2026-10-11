from datetime import datetime
import os
import re


def read_previous_yaml(yaml_path):
    """Return the full text of an existing output yaml, or None if absent."""
    if not os.path.isfile(yaml_path):
        return None
    with open(yaml_path, 'r', encoding='utf-8') as f:
        return f.read()


def read_previous_wait_for_datum(prev_text):
    """Return the raw wait_for_datum value from previous yaml text, or the default."""
    if prev_text:
        match = re.search(r'^wait_for_datum:[ \t]*(.+?)[ \t]*$', prev_text, re.MULTILINE)
        if match:
            return match.group(1)
    return "'false'"


def _fmt_list(values):
    return '[' + ', '.join(f'{v:.6f}' for v in values) + ']'


def render_pose_yaml(datum, x, y, yaw_rad, wait_for_datum="'false'"):
    lat, lon, alt = datum
    return (
        '# rccar_initial_pose.yaml\n'
        '\n'
        f"wait_for_datum: {wait_for_datum}\n"
        f"datum: '[{lat:.6f}, {lon:.6f}, {alt:.1f}]'\n"
        '\n'
        f"initial_pose_xyz: '[{x:.6f}, {y:.6f}, 0.0]'\n"
        f"initial_pose_rpy: '[0.0, 0.0, {yaw_rad:.6f}]'\n"
    )


def yaml_output_path(cfg, now=None):
    if cfg.overwrite_config:
        return os.path.abspath(cfg.yaml_path)
    now = now or datetime.now()
    stem = os.path.splitext(os.path.basename(cfg.yaml_path))[0]
    name = f'{stem}_{now.strftime("%Y%m%d_%H%M%S")}.yaml'
    return os.path.abspath(os.path.join(cfg.output_dir, name))


def render_result_txt(cfg, result, prev, timestamp):
    lines = [
        'Initial pose measurement result',
        f'Timestamp: {timestamp}',
        '',
        f'Datum (lat, lon, alt): {_fmt_list(cfg.datum)}',
        f'Map origin (local x, y) [m]: {cfg.map_origin[0]:.4f}, {cfg.map_origin[1]:.4f}',
        '',
        'Start GNSS (lat, lon): '
        f'{result.start_lat:.8f}, {result.start_lon:.8f}',
        'Start local (x, y) from datum [m]: '
        f'{result.start_local[0]:.4f}, {result.start_local[1]:.4f}',
        'Stop GNSS (lat, lon): '
        f'{result.stop_lat:.8f}, {result.stop_lon:.8f}',
        'Stop local (x, y) from datum [m]: '
        f'{result.stop_local[0]:.4f}, {result.stop_local[1]:.4f}',
        f'Moved distance [m]: {result.moved_m:.4f}',
        '',
        f'Yaw [deg] (East = 0, CCW positive): {result.yaw_deg:.4f}',
        f'Yaw [rad]: {result.yaw_rad:.6f}',
        f'Stop position local (x, y) from map origin [m]: {result.x:.4f}, {result.y:.4f}',
        '',
    ]
    if prev is None:
        lines.append('Previous yaml (backup before overwrite): none (no previous yaml found)')
    else:
        lines.append('Previous yaml (backup before overwrite):')
        lines.append(prev.rstrip('\n'))
    return '\n'.join(lines) + '\n'


def save_results(cfg, result, now=None):
    now = now or datetime.now()
    yaml_path = yaml_output_path(cfg, now)
    txt_path = os.path.abspath(cfg.txt_path)

    prev = read_previous_yaml(os.path.abspath(cfg.yaml_path))
    txt = render_result_txt(cfg, result, prev, now.strftime('%Y-%m-%d %H:%M:%S'))
    pose = render_pose_yaml(
        cfg.datum, result.x, result.y, result.yaw_rad,
        wait_for_datum=read_previous_wait_for_datum(prev),
    )

    for path in (yaml_path, txt_path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(txt_path, 'a', encoding='utf-8') as f:
        f.write(txt)
    with open(yaml_path, 'w', encoding='utf-8') as f:
        f.write(pose)
    return yaml_path, txt_path
