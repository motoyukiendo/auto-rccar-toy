import math

from route_publisher.route_geometry import (
    cut_after, cut_before, quaternion_to_yaw, route_length, trim_before, Waypoint,
    yaw_to_quaternion,
)


def _line(n=11, step=10.0):
    return [Waypoint(i * step, 0.0, 0.0) for i in range(n)]


def test_quaternion_roundtrip():
    for yaw in (-3.0, -0.5, 0.0, 1.2, 3.0):
        assert math.isclose(quaternion_to_yaw(*yaw_to_quaternion(yaw)), yaw, abs_tol=1e-9)


def test_cut_before_starts_at_closest_point():
    wps = cut_before(_line(), 25.0, 3.0)
    assert math.isclose(wps[0].x, 25.0) and math.isclose(wps[0].y, 0.0)
    assert math.isclose(wps[1].x, 30.0)
    assert math.isclose(wps[0].yaw, 0.0)
    assert len(wps) == 9


def test_cut_before_single_point_is_unchanged():
    assert cut_before([Waypoint(0.0, 0.0, 0.0)], 1.0, 1.0) == [Waypoint(0.0, 0.0, 0.0)]


def test_cut_after_limits_length():
    wps = cut_after(_line(), 35.0)
    assert math.isclose(route_length(wps), 35.0)
    assert math.isclose(wps[-1].x, 35.0)
    assert len(wps) == 5


def test_cut_after_no_limit():
    assert cut_after(_line(), -1.0) == _line()
    assert cut_after(_line(), 1000.0) == _line()


def test_trim_before_skips_route_inside_radius():
    wps = trim_before(_line(), 20.0, 0.0, 2.0)
    assert math.isclose(wps[0].x, 22.0)
    assert math.isclose(wps[0].yaw, 0.0)


def test_trim_before_far_from_route_is_unchanged():
    assert trim_before(_line(), 50.0, 50.0, 2.0) == _line()
