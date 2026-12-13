from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

from orbitpass.frames import look_angles
from orbitpass.passes import Station, find_passes
from orbitpass.satellite import parse_tle

DATA = Path(__file__).parent / "data" / "verification.tle"
LUX = Station("Luxembourg", 49.6116, 6.1319, 0.3)
START = datetime(2006, 6, 27, tzinfo=timezone.utc)


@pytest.fixture
def leo():
    return parse_tle(DATA.read_text())[1]


@pytest.fixture
def passes(leo):
    return find_passes(leo, LUX, START, hours=24, min_elevation=10)


def test_number_of_passes(passes):
    assert len(passes) == 5


def test_first_pass_matches_reference(passes):
    # Reference values computed independently with Skyfield's find_events.
    first = passes[0]
    assert abs((first.rise - datetime(2006, 6, 27, 8, 48, 41, tzinfo=timezone.utc)).total_seconds()) < 2
    assert abs((first.set - datetime(2006, 6, 27, 8, 54, 39, tzinfo=timezone.utc)).total_seconds()) < 2
    assert first.max_elevation == pytest.approx(15.4, abs=0.1)


def test_passes_are_ordered_and_consistent(passes):
    for p in passes:
        assert p.rise < p.culmination < p.set
        assert 10 <= p.max_elevation <= 90
        assert timedelta(minutes=1) < p.duration < timedelta(minutes=20)
    rises = [p.rise for p in passes]
    assert rises == sorted(rises)


def test_elevation_at_rise_equals_threshold(leo, passes):
    for p in passes:
        _, el, _ = look_angles(leo.ecef([p.rise])[0], LUX.lat, LUX.lon, LUX.alt_km)
        assert el == pytest.approx(10.0, abs=0.05)


def test_agrees_with_skyfield(leo):
    skyfield = pytest.importorskip("skyfield.api")
    ts = skyfield.load.timescale(builtin=True)
    ref = skyfield.EarthSatellite(leo.line1, leo.line2, "ref", ts)
    site = skyfield.wgs84.latlon(LUX.lat, LUX.lon, LUX.alt_km * 1000)
    times = [START + timedelta(minutes=m) for m in range(0, 24 * 60, 17)]
    az, el, rng = look_angles(leo.ecef(times), LUX.lat, LUX.lon, LUX.alt_km)
    alt_ref, az_ref, dist_ref = (ref - site).at(ts.from_datetimes(times)).altaz()
    assert np.max(np.abs(el - alt_ref.degrees)) < 0.01
    assert np.max(np.abs(rng - dist_ref.km)) < 0.2
