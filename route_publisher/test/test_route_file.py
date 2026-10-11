import math
import os

import pytest

from route_publisher.config import config_from_dict, PACKAGE_ROOT, parse_mode
from route_publisher.route_file import (
    list_route_files, load_route, resolve_route_path, RouteError,
)

ROUTE_DIR = os.path.join(PACKAGE_ROOT, 'route')


def test_config_defaults_and_route_dir_resolution():
    cfg = config_from_dict({})
    assert cfg.route_dir == ROUTE_DIR
    assert cfg.map_frame == 'map'
    assert config_from_dict({'route_dir': '/tmp/x'}).route_dir == '/tmp/x'


def test_config_rejects_invalid_values():
    with pytest.raises(ValueError):
        config_from_dict({'navigation': {'path_trim_radius': 0.0}})


def test_parse_mode():
    assert parse_mode('to_pose') == 1
    assert parse_mode('THROUGH-POSES') == 2
    assert parse_mode('2') == 2
    with pytest.raises(ValueError):
        parse_mode('fly')


def test_list_and_resolve_route_files():
    names = list_route_files(ROUTE_DIR)
    assert 'toki-route-001.csv' in names
    assert resolve_route_path(ROUTE_DIR, names[0]) == os.path.join(ROUTE_DIR, names[0])
    with pytest.raises(RouteError):
        list_route_files(os.path.join(ROUTE_DIR, 'missing'))


def test_load_route_headings_follow_segments():
    route = load_route(os.path.join(ROUTE_DIR, 'toki-route-001.csv'))
    assert len(route.points) == len(route.latlons) >= 2
    p0, p1, p2 = route.points[:3]
    assert math.isclose(p0.yaw, math.atan2(p1.y - p0.y, p1.x - p0.x))
    assert math.isclose(p1.yaw, p0.yaw)
    assert math.isclose(p2.yaw, math.atan2(p2.y - p1.y, p2.x - p1.x))
    assert route.utm_zones[0] == 53
    assert 3900000 < p0.y < 3930000


def test_load_route_errors(tmp_path):
    no_wkt = tmp_path / 'a.csv'
    no_wkt.write_text('x,y\n1,2\n', encoding='utf-8')
    one_point = tmp_path / 'b.csv'
    one_point.write_text('WKT\n"POINT (137.19 35.36)"\n', encoding='utf-8')
    for path in (no_wkt, one_point, tmp_path / 'missing.csv'):
        with pytest.raises(RouteError):
            load_route(str(path))
