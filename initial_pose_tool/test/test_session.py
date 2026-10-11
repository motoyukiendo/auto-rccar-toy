import math

import pytest

from initial_pose_tool.config import config_from_dict
from initial_pose_tool.session import CancelledError, Fix, SessionError, run_measurement


DATUM = [35.362979, 137.193920, 0.0]
RTK = 2


def _cfg(**over):
    data = {
        'datum': DATUM,
        'map_origin': [0.0, 0.0],
        'gnss': {'require_rtk_fixed': True, 'rtk_fixed_status': RTK,
                 'fix_timeout_sec': 1.0, 'fix_max_age_sec': 2.0, 'stop_settle_sec': 5.0},
        'motion': {'distance_m': 0.3, 'forward_speed': 0.1, 'min_move_m': 0.1,
                   'timeout_sec': 30.0, 'cmd_rate_hz': 10.0},
    }
    data.update(over)
    return config_from_dict(data)


class SimIO:
    """Simulated car on a flat ENU plane with a simulated GNSS receiver."""

    def __init__(self, heading_rad, status=RTK, start=(0.0, 0.0)):
        self.t = 0.0
        self.x, self.y = start
        self.vx, self.vy = math.cos(heading_rad), math.sin(heading_rad)
        self.v = 0.0
        self.status = status
        self.cancel_after = None
        self.calls = 0

    def latest_fix(self):
        a, e2 = 6378137.0, 6.69437999014e-3
        lat0 = math.radians(DATUM[0])
        denom = math.sqrt(1.0 - e2 * math.sin(lat0) ** 2)
        m_per_rad_lat = a * (1.0 - e2) / denom ** 3
        n_per_rad_lon = a / denom * math.cos(lat0)
        lat = DATUM[0] + math.degrees(self.y / m_per_rad_lat)
        lon = DATUM[1] + math.degrees(self.x / n_per_rad_lon)
        return Fix(lat, lon, self.status, self.t)

    def publish_linear_x(self, v):
        self.v = v

    def now(self):
        return self.t

    def sleep(self, sec):
        self.t += sec
        self.x += self.v * sec * self.vx
        self.y += self.v * sec * self.vy

    def cancelled(self):
        self.calls += 1
        return self.cancel_after is not None and self.calls > self.cancel_after


def test_heading_matches_simulated_drive_direction():
    io = SimIO(heading_rad=math.radians(45.0))
    result = run_measurement(_cfg(), io, log=lambda _: None)
    assert math.isclose(result.yaw_deg, 45.0, abs_tol=0.05)
    assert math.isclose(result.yaw_rad, math.radians(45.0), abs_tol=1e-3)
    assert result.moved_m >= 0.3
    assert io.v == 0.0


def test_stop_position_is_relative_to_map_origin():
    cfg = _cfg(map_origin=[1.0, 2.0])
    io = SimIO(heading_rad=0.0, start=(0.0, 0.0))
    result = run_measurement(cfg, io, log=lambda _: None)
    assert math.isclose(result.x, result.stop_local[0] - 1.0)
    assert math.isclose(result.y, result.stop_local[1] - 2.0)


def test_non_rtk_fix_is_rejected_when_rtk_required():
    io = SimIO(heading_rad=0.0, status=1)
    with pytest.raises(SessionError, match='RTK fixed'):
        run_measurement(_cfg(), io, log=lambda _: None)


def test_non_rtk_fix_is_accepted_when_rtk_not_required():
    cfg = _cfg(gnss={'require_rtk_fixed': False, 'rtk_fixed_status': RTK})
    io = SimIO(heading_rad=0.0, status=1)
    result = run_measurement(cfg, io, log=lambda _: None)
    assert math.isclose(result.yaw_deg, 0.0, abs_tol=0.05)


def test_cancel_stops_run_with_cancelled_error():
    io = SimIO(heading_rad=0.0)
    io.cancel_after = 3
    with pytest.raises(CancelledError):
        run_measurement(_cfg(), io, log=lambda _: None)
    assert io.v == 0.0


