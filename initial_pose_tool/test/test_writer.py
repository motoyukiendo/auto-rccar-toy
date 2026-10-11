import os
from datetime import datetime

from initial_pose_tool.config import PACKAGE_ROOT, config_from_dict, resolve_output_path
from initial_pose_tool.session import MeasureResult
from initial_pose_tool.writer import read_previous_yaml, render_pose_yaml, save_results, yaml_output_path


def _cfg(tmp_path, overwrite):
    return config_from_dict({
        'datum': [35.362979, 137.193920, 0.0],
        'map_origin': [0.0, 0.0],
        'output': {
            'overwrite_config': overwrite,
            'yaml_path': str(tmp_path / 'out' / 'rccar_initial_pose.yaml'),
            'txt_path': str(tmp_path / 'out' / 'result.txt'),
            'output_dir': str(tmp_path / 'out'),
        },
    })


def _result(x, y, yaw_rad):
    return MeasureResult(
        start_lat=35.0, start_lon=137.0, stop_lat=35.0, stop_lon=137.0,
        start_local=(0.0, 0.0), stop_local=(x, y), moved_m=0.3,
        yaw_rad=yaw_rad, yaw_deg=yaw_rad * 180.0 / 3.141592653589793, x=x, y=y,
    )


def test_relative_output_paths_resolve_from_package_root(tmp_path):
    cfg = config_from_dict({
        'datum': [35.0, 137.0, 0.0],
        'output': {'yaml_path': 'output/a.yaml', 'txt_path': 'output/a.txt', 'output_dir': 'output'},
    })
    assert cfg.yaml_path == os.path.join(PACKAGE_ROOT, 'output', 'a.yaml')
    assert cfg.output_dir == os.path.join(PACKAGE_ROOT, 'output')


def test_absolute_output_paths_are_used_as_is(tmp_path):
    cfg = _cfg(tmp_path, overwrite=True)
    assert cfg.yaml_path == str(tmp_path / 'out' / 'rccar_initial_pose.yaml')
    assert resolve_output_path('/abs/x.yaml') == '/abs/x.yaml'


def test_yaml_matches_expected_format():
    text = render_pose_yaml([35.362979, 137.193920, 0.0], 0.25, -0.5, 0.785398)
    assert text.splitlines()[0] == '# rccar_initial_pose.yaml'
    assert "wait_for_datum: 'false'" in text
    assert "datum: '[35.362979, 137.193920, 0.0]'" in text
    assert "initial_pose_xyz: '[0.250000, -0.500000, 0.0]'" in text
    assert "initial_pose_rpy: '[0.0, 0.0, 0.785398]'" in text


def test_second_save_keeps_full_previous_yaml_as_backup(tmp_path):
    cfg = _cfg(tmp_path, overwrite=True)
    save_results(cfg, _result(1.0, 2.0, 0.5), now=datetime(2024, 1, 1, 12, 0, 0))
    with open(cfg.yaml_path, 'a', encoding='utf-8') as f:
        f.write("extra_key: 'keep me'\n")
    previous = read_previous_yaml(cfg.yaml_path)

    _, txt_path = save_results(cfg, _result(3.0, 4.0, 1.5), now=datetime(2024, 1, 1, 12, 5, 0))
    with open(txt_path, encoding='utf-8') as f:
        txt = f.read()
    assert previous.rstrip('\n') in txt
    assert "extra_key: 'keep me'" in txt
    assert "wait_for_datum: 'false'" in txt
    assert "initial_pose_xyz: '[1.000000, 2.000000, 0.0]'" in txt


def test_txt_is_appended_not_overwritten(tmp_path):
    cfg = _cfg(tmp_path, overwrite=True)
    _, txt_path = save_results(cfg, _result(1.0, 2.0, 0.5), now=datetime(2024, 1, 1, 12, 0, 0))
    save_results(cfg, _result(3.0, 4.0, 1.5), now=datetime(2024, 1, 1, 12, 5, 0))
    with open(txt_path, encoding='utf-8') as f:
        txt = f.read()
    assert txt.count('Initial pose measurement result') == 2
    assert 'Timestamp: 2024-01-01 12:00:00' in txt
    assert 'Timestamp: 2024-01-01 12:05:00' in txt


def test_wait_for_datum_value_is_preserved_on_overwrite(tmp_path):
    cfg = _cfg(tmp_path, overwrite=True)
    os.makedirs(os.path.dirname(cfg.yaml_path), exist_ok=True)
    with open(cfg.yaml_path, 'w', encoding='utf-8') as f:
        f.write("wait_for_datum: 'true'\ndatum: '[0.0, 0.0, 0.0]'\n")
    yaml_path, _ = save_results(cfg, _result(1.0, 2.0, 0.5), now=datetime(2024, 1, 1, 12, 0, 0))
    with open(yaml_path, encoding='utf-8') as f:
        assert "wait_for_datum: 'true'" in f.read()


def test_overwrite_off_writes_timestamped_yaml_in_output_dir(tmp_path):
    cfg = _cfg(tmp_path, overwrite=False)
    path = yaml_output_path(cfg, now=datetime(2024, 5, 6, 7, 8, 9))
    assert os.path.dirname(path) == os.path.abspath(cfg.output_dir)
    assert os.path.basename(path) == 'rccar_initial_pose_20240506_070809.yaml'

    yaml_path, _ = save_results(cfg, _result(0.1, 0.2, 0.0), now=datetime(2024, 5, 6, 7, 8, 9))
    assert os.path.isfile(yaml_path)
    assert not os.path.exists(cfg.yaml_path)
