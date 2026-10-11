from collections import namedtuple
import math
from typing import Optional, Protocol

from .geo import heading_from_displacement, latlon_to_enu


Fix = namedtuple('Fix', ['lat', 'lon', 'status', 'stamp'])

MeasureResult = namedtuple('MeasureResult', [
    'start_lat', 'start_lon', 'stop_lat', 'stop_lon',
    'start_local', 'stop_local', 'moved_m',
    'yaw_rad', 'yaw_deg', 'x', 'y',
])


class SessionError(RuntimeError):
    pass


class CancelledError(SessionError):
    pass


class MotionIO(Protocol):
    def latest_fix(self) -> Optional[Fix]: ...
    def publish_linear_x(self, v: float) -> None: ...
    def now(self) -> float: ...
    def sleep(self, sec: float) -> None: ...
    def cancelled(self) -> bool: ...


def _check_cancel(io):
    if io.cancelled():
        raise CancelledError('cancelled by user')


def _fresh_valid_fix(cfg, io):
    fix = io.latest_fix()
    if fix is None:
        return None
    if io.now() - fix.stamp > cfg.fix_max_age_sec:
        return None
    if cfg.require_rtk_fixed and fix.status != cfg.rtk_fixed_status:
        return None
    return fix


def wait_for_fix(cfg, io, log, label):
    deadline = io.now() + cfg.fix_timeout_sec
    while True:
        _check_cancel(io)
        fix = _fresh_valid_fix(cfg, io)
        if fix is not None:
            log(f'{label} GNSS fix: lat={fix.lat:.8f} lon={fix.lon:.8f} status={fix.status}')
            return fix
        if io.now() >= deadline:
            need = 'RTK fixed GNSS fix' if cfg.require_rtk_fixed else 'GNSS fix'
            raise SessionError(f'timeout waiting for {need} ({label})')
        io.sleep(0.2)


def _hold_zero(cfg, io, duration):
    period = 1.0 / cfg.cmd_rate_hz
    end = io.now() + duration
    while True:
        io.publish_linear_x(0.0)
        remaining = end - io.now()
        if remaining <= 0.0:
            return
        io.sleep(min(period, remaining))
        _check_cancel(io)


def _drive_straight(cfg, io, log, start_local):
    period = 1.0 / cfg.cmd_rate_hz
    t0 = io.now()
    log(f'driving straight at {cfg.forward_speed} m/s for {cfg.distance_m} m')
    try:
        while True:
            _check_cancel(io)
            if io.now() - t0 > cfg.timeout_sec:
                raise SessionError(f'timeout: {cfg.distance_m} m not reached in {cfg.timeout_sec} s')
            io.publish_linear_x(cfg.forward_speed)
            fix = _fresh_valid_fix(cfg, io)
            if fix is not None:
                x, y = latlon_to_enu(fix.lat, fix.lon, cfg.datum[0], cfg.datum[1])
                moved = math.hypot(x - start_local[0], y - start_local[1])
                if moved >= cfg.distance_m:
                    log(f'target distance reached: {moved:.3f} m')
                    return
            io.sleep(period)
    finally:
        for _ in range(3):
            io.publish_linear_x(0.0)


def run_measurement(cfg, io, log=print):
    """Drive straight for cfg.distance_m and compute the heading from the GNSS displacement."""
    start = wait_for_fix(cfg, io, log, 'start')
    start_local = latlon_to_enu(start.lat, start.lon, cfg.datum[0], cfg.datum[1])

    _drive_straight(cfg, io, log, start_local)

    log(f'holding stop for {cfg.stop_settle_sec} s before sampling GNSS')
    _hold_zero(cfg, io, cfg.stop_settle_sec)
    stop = wait_for_fix(cfg, io, log, 'stop')
    stop_local = latlon_to_enu(stop.lat, stop.lon, cfg.datum[0], cfg.datum[1])

    dx = stop_local[0] - start_local[0]
    dy = stop_local[1] - start_local[1]
    moved = math.hypot(dx, dy)
    if moved < cfg.min_move_m:
        raise SessionError(f'moved only {moved:.3f} m (min {cfg.min_move_m} m); heading is unreliable')

    yaw_rad, yaw_deg = heading_from_displacement(dx, dy)
    return MeasureResult(
        start_lat=start.lat, start_lon=start.lon,
        stop_lat=stop.lat, stop_lon=stop.lon,
        start_local=start_local, stop_local=stop_local,
        moved_m=moved, yaw_rad=yaw_rad, yaw_deg=yaw_deg,
        x=stop_local[0] - cfg.map_origin[0],
        y=stop_local[1] - cfg.map_origin[1],
    )
