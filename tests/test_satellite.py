from datetime import timedelta
from pathlib import Path

import numpy as np
import pytest

from orbitpass.satellite import parse_tle

DATA = Path(__file__).parent / "data" / "verification.tle"


@pytest.fixture
def sats():
    return parse_tle(DATA.read_text())


def test_parse_three_line_tles(sats):
    assert [s.norad_id for s in sats] == [5, 28057]
    assert sats[0].name.startswith("VANGUARD 1")


def test_parse_two_line_tles():
    lines = DATA.read_text().splitlines()
    two_line = "\n".join([lines[1], lines[2]])
    sats = parse_tle(two_line)
    assert len(sats) == 1 and sats[0].name == "NORAD 00005"


def test_vallado_reference_state_at_epoch(sats):
    # Vallado et al. (2006), "Revisiting Spacetrack Report #3", test case 00005, t = 0.
    # Tolerance of 10 cm covers rounding the epoch to whole microseconds.
    r, v = sats[0].propagate([sats[0].epoch])
    assert np.allclose(r[0], [7022.46529266, -1400.08296755, 0.03995155], atol=1e-4)
    assert np.allclose(v[0], [1.893841015, 6.405893759, 4.534807250], atol=1e-6)


def test_leo_altitude_is_plausible(sats):
    leo = sats[1]
    times = [leo.epoch + timedelta(minutes=m) for m in range(0, 200, 10)]
    lat, lon, alt = leo.subpoint(times)
    assert np.all((alt > 700) & (alt < 850))  # low Earth orbit, about 780-800 km here
    # Inclination 98.43 deg, so latitude can never exceed 180 - 98.43 = 81.57 deg.
    assert np.all(np.abs(lat) <= 81.6)
