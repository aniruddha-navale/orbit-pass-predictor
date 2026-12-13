"""Loading two-line element sets and propagating them with SGP4."""

from __future__ import annotations

import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import numpy as np
from sgp4.api import SGP4_ERRORS, Satrec

from .frames import ecef_to_geodetic, julian_date, teme_to_ecef

CELESTRAK_GP = "https://celestrak.org/NORAD/elements/gp.php?GROUP={group}&FORMAT=tle"


@dataclass
class Satellite:
    name: str
    line1: str
    line2: str

    def __post_init__(self):
        self.satrec = Satrec.twoline2rv(self.line1, self.line2)

    @property
    def norad_id(self) -> int:
        return int(self.satrec.satnum)

    @property
    def epoch(self) -> datetime:
        jd = self.satrec.jdsatepoch + self.satrec.jdsatepochF
        return datetime(2000, 1, 1, 12, tzinfo=timezone.utc) + timedelta(days=jd - 2451545.0)

    def propagate(self, times: list[datetime]) -> tuple[np.ndarray, np.ndarray]:
        """TEME position (km) and velocity (km/s) at each time, shape (n, 3)."""
        jd = np.array([julian_date(t) for t in times])
        whole = np.floor(jd)
        error, r, v = self.satrec.sgp4_array(whole, jd - whole)
        if np.any(error):
            code = int(error[np.nonzero(error)[0][0]])
            raise RuntimeError(f"SGP4 error for {self.name}: {SGP4_ERRORS.get(code, code)}")
        return r, v

    def ecef(self, times: list[datetime]) -> np.ndarray:
        """Earth-fixed position (km) at each time."""
        r, _ = self.propagate(times)
        jd = np.array([julian_date(t) for t in times])
        return teme_to_ecef(r, jd)

    def subpoint(self, times: list[datetime]):
        """Latitude, longitude (deg) and altitude (km) of the point below the satellite."""
        return ecef_to_geodetic(self.ecef(times))


def parse_tle(text: str) -> list[Satellite]:
    """Parse a block of 3-line TLEs (name, line 1, line 2)."""
    lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
    sats = []
    i = 0
    while i < len(lines):
        if lines[i].startswith("1 ") and i + 1 < len(lines) and lines[i + 1].startswith("2 "):
            name, l1, l2 = f"NORAD {lines[i][2:7].strip()}", lines[i], lines[i + 1]
            i += 2
        elif i + 2 < len(lines) and lines[i + 1].startswith("1 ") and lines[i + 2].startswith("2 "):
            name, l1, l2 = lines[i].strip(), lines[i + 1], lines[i + 2]
            i += 3
        else:
            i += 1
            continue
        sats.append(Satellite(name, l1, l2))
    return sats


def fetch_celestrak(group: str = "stations", timeout: float = 30.0) -> list[Satellite]:
    """Download current TLEs for a CelesTrak group (e.g. 'stations', 'weather', 'gps-ops')."""
    url = CELESTRAK_GP.format(group=group)
    request = urllib.request.Request(url, headers={"User-Agent": "orbitpass/0.1"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return parse_tle(response.read().decode())
