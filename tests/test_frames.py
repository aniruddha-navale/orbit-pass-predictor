import numpy as np
import pytest

from orbitpass.frames import (
    WGS84_A,
    ecef_to_geodetic,
    geodetic_to_ecef,
    gmst,
    look_angles,
)


def test_gmst_at_j2000():
    # Standard value: 280.46061837 deg at 2000-01-01 12:00 UT1.
    assert np.rad2deg(gmst(2451545.0)) == pytest.approx(280.46061837, abs=1e-6)


def test_equator_prime_meridian():
    assert np.allclose(geodetic_to_ecef(0.0, 0.0, 0.0), [WGS84_A, 0.0, 0.0])


@pytest.mark.parametrize(
    "lat, lon, alt",
    [(49.6116, 6.1319, 0.3), (-33.9, 151.2, 0.0), (89.0, -45.0, 1.0), (0.0, 179.9, 400.0)],
)
def test_geodetic_round_trip(lat, lon, alt):
    r = geodetic_to_ecef(lat, lon, alt)
    lat2, lon2, alt2 = ecef_to_geodetic(r)
    assert lat2 == pytest.approx(lat, abs=1e-9)
    assert lon2 == pytest.approx(lon, abs=1e-9)
    assert alt2 == pytest.approx(alt, abs=1e-6)


def test_satellite_straight_overhead_has_90_deg_elevation():
    lat, lon = 49.6, 6.1
    station = geodetic_to_ecef(lat, lon, 0.0)
    above = geodetic_to_ecef(lat, lon, 500.0)
    az, el, rng = look_angles(above, lat, lon, 0.0)
    assert el == pytest.approx(90.0, abs=1e-6)
    assert rng == pytest.approx(np.linalg.norm(above - station), rel=1e-12)


def test_azimuth_points_north_and_east():
    lat, lon = 0.0, 0.0
    north_target = geodetic_to_ecef(1.0, 0.0, 300.0)
    east_target = geodetic_to_ecef(0.0, 1.0, 300.0)
    assert look_angles(north_target, lat, lon)[0] == pytest.approx(0.0, abs=1e-6)
    assert look_angles(east_target, lat, lon)[0] == pytest.approx(90.0, abs=1e-6)
