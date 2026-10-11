import math

from initial_pose_tool.geo import heading_from_displacement, latlon_to_enu


DATUM_LAT = 35.362979
DATUM_LON = 137.193920


def test_latlon_to_enu_east_and_north_are_positive():
    east, _ = latlon_to_enu(DATUM_LAT, DATUM_LON + 1e-6, DATUM_LAT, DATUM_LON)
    _, north = latlon_to_enu(DATUM_LAT + 1e-6, DATUM_LON, DATUM_LAT, DATUM_LON)
    assert 0.05 < east < 0.1
    assert 0.1 < north < 0.12


def test_heading_east_is_zero_and_ccw_positive():
    assert heading_from_displacement(1.0, 0.0) == (0.0, 0.0)
    _, deg = heading_from_displacement(0.0, 1.0)
    assert math.isclose(deg, 90.0)
    _, deg = heading_from_displacement(-1.0, 0.0)
    assert math.isclose(abs(deg), 180.0)
