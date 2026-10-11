import math

WGS84_A = 6378137.0
WGS84_E2 = 6.69437999014e-3


def latlon_to_enu(lat, lon, datum_lat, datum_lon):
    """Convert lat/lon (deg) to local East/North metres relative to the datum."""
    lat0 = math.radians(datum_lat)
    denom = math.sqrt(1.0 - WGS84_E2 * math.sin(lat0) ** 2)
    meridian_radius = WGS84_A * (1.0 - WGS84_E2) / denom ** 3
    prime_vertical_radius = WGS84_A / denom
    east = math.radians(lon - datum_lon) * prime_vertical_radius * math.cos(lat0)
    north = math.radians(lat - datum_lat) * meridian_radius
    return east, north


def heading_from_displacement(dx, dy):
    """Return (yaw_rad, yaw_deg) of a displacement; East = 0, CCW positive, range (-180, 180]."""
    yaw_rad = math.atan2(dy, dx)
    return yaw_rad, math.degrees(yaw_rad)
