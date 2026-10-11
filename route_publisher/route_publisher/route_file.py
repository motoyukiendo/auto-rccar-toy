import csv
from collections import namedtuple
import math
import os

from pyproj import Proj
from shapely import wkt


# UTM position [m] and heading [rad] of a route point.
RoutePoint = namedtuple('RoutePoint', ['x', 'y', 'yaw'])

# latlons are (lat, lon) in degrees; points are the same positions in UTM.
Route = namedtuple('Route', ['path', 'latlons', 'points', 'utm_zones'])


class RouteError(RuntimeError):
    pass


def list_route_files(route_dir):
    """Sorted csv file names in route_dir."""
    if not os.path.isdir(route_dir):
        raise RouteError(f'route directory not found: {route_dir}')
    return sorted(
        name for name in os.listdir(route_dir)
        if name.lower().endswith('.csv') and os.path.isfile(os.path.join(route_dir, name)))


def resolve_route_path(route_dir, name):
    """Absolute or existing relative path as is, otherwise a file in route_dir."""
    name = os.path.expanduser(name)
    if os.path.isabs(name) or os.path.isfile(name):
        return os.path.abspath(name)
    return os.path.join(route_dir, name)


def latlon_to_utm(lat, lon):
    zone = int(divmod(lon, 6)[0]) + 31
    utmx, utmy = Proj(proj='utm', zone=zone, ellps='WGS84')(lon, lat)
    if lat < 0:
        utmy += 10000000
    return zone, utmx, utmy


def load_route(path):
    """Read a route csv with a WKT column of POINT (lon lat) and return it as a Route."""
    try:
        with open(path, 'r', encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            if 'WKT' not in (reader.fieldnames or []):
                raise RouteError(f'WKT column not found: {path}')
            geoms = [wkt.loads(row['WKT']) for row in reader if row['WKT'].strip()]
    except OSError as e:
        raise RouteError(f'cannot read route file: {e}') from e
    except Exception as e:
        if isinstance(e, RouteError):
            raise
        raise RouteError(f'invalid route file {path}: {e}') from e

    if len(geoms) < 2:
        raise RouteError(f'route needs at least 2 points: {path}')
    if any(g.geom_type != 'Point' for g in geoms):
        raise RouteError(f'route WKT must be POINT: {path}')

    latlons, xys, zones = [], [], []
    for g in geoms:
        zone, x, y = latlon_to_utm(g.y, g.x)
        latlons.append((g.y, g.x))
        xys.append((x, y))
        zones.append(zone)

    # Each point takes the heading of the segment that ends at it; the first one takes the first segment.
    yaws = [0.0] * len(xys)
    for i in range(len(xys) - 1):
        theta = math.atan2(xys[i + 1][1] - xys[i][1], xys[i + 1][0] - xys[i][0])
        if i == 0:
            yaws[0] = theta
        yaws[i + 1] = theta

    points = [RoutePoint(x, y, yaw) for (x, y), yaw in zip(xys, yaws)]
    return Route(path=path, latlons=latlons, points=points, utm_zones=zones)
