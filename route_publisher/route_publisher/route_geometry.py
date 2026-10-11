from collections import namedtuple
import math
import sys

from shapely.geometry import LineString, Point
from shapely.ops import nearest_points


# Planar pose: position [m] and heading [rad].
Waypoint = namedtuple('Waypoint', ['x', 'y', 'yaw'])


def yaw_to_quaternion(yaw):
    """Return (x, y, z, w) of a rotation about Z."""
    return 0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0)


def quaternion_to_yaw(x, y, z, w):
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def _heading(dx, dy, fallback):
    if math.hypot(dx, dy) < 1e-9:
        return fallback
    return math.atan2(dy, dx)


def _line(wps):
    return LineString([(wp.x, wp.y) for wp in wps])


def _segment_index_at(wps, distance):
    """Index of the segment of the polyline that contains the given distance from the start."""
    total = 0.0
    i = 0
    while i < len(wps) - 1:
        seg = math.hypot(wps[i + 1].x - wps[i].x, wps[i + 1].y - wps[i].y)
        if total + seg >= distance:
            break
        total += seg
        i += 1
    return i


def cut_before(wps, now_x, now_y):
    """Drop the part of the route behind the closest point to (now_x, now_y) and start from that point."""
    wps = list(wps)
    if len(wps) < 2:
        return wps

    point = Point(now_x, now_y)
    wp_index = 0
    nearest_point = point
    nearest_distance = sys.float_info.max
    for i in range(len(wps) - 1):
        segment = LineString([(wps[i].x, wps[i].y), (wps[i + 1].x, wps[i + 1].y)])
        _, on_line = nearest_points(point, segment)
        distance = math.hypot(on_line.x - now_x, on_line.y - now_y)
        if distance <= nearest_distance:
            nearest_distance = distance
            wp_index = i
            nearest_point = on_line

    nxt = wps[wp_index + 1]
    yaw = _heading(nxt.x - nearest_point.x, nxt.y - nearest_point.y, nxt.yaw)
    del wps[:wp_index + 1]
    wps.insert(0, Waypoint(nearest_point.x, nearest_point.y, yaw))
    return wps


def cut_after(wps, max_distance):
    """Keep only max_distance of the route from its start. A negative max_distance means no limit."""
    wps = list(wps)
    if len(wps) < 2 or max_distance < 0.0:
        return wps

    line = _line(wps)
    if line.length <= max_distance:
        return wps

    cut_point = line.interpolate(max_distance)
    i = _segment_index_at(wps, max_distance)
    yaw = _heading(cut_point.x - wps[i].x, cut_point.y - wps[i].y, wps[i].yaw)
    del wps[i + 1:]
    wps.append(Waypoint(cut_point.x, cut_point.y, yaw))
    return wps


def trim_before(wps, now_x, now_y, radius):
    """Skip the route start inside the circle of the given radius around (now_x, now_y)."""
    wps = list(wps)
    if len(wps) < 2:
        return wps

    point = Point(now_x, now_y)
    line = _line(wps)
    intersections = line.intersection(point.buffer(radius).boundary)
    if intersections.is_empty:
        return wps

    if intersections.geom_type == 'Point':
        candidates = [intersections]
    elif intersections.geom_type == 'MultiPoint':
        candidates = list(intersections.geoms)
    else:
        return wps

    projected_distance = line.project(point)
    cut_distance = sys.float_info.max
    for p in candidates:
        distance = line.project(p)
        if projected_distance <= distance <= cut_distance:
            cut_distance = distance

    if cut_distance >= line.length:
        return wps

    cut_point = line.interpolate(cut_distance)
    i = _segment_index_at(wps, cut_distance)
    yaw = _heading(cut_point.x - wps[i].x, cut_point.y - wps[i].y, wps[i].yaw)
    del wps[:i + 1]
    wps.insert(0, Waypoint(cut_point.x, cut_point.y, yaw))
    return wps


def route_length(wps):
    if len(wps) < 2:
        return 0.0
    return _line(wps).length
