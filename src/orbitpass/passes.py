"""Prediction of satellite passes over a ground station."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np

from .frames import look_angles
from .satellite import Satellite


@dataclass(frozen=True)
class Station:
    name: str
    lat: float  # degrees north
    lon: float  # degrees east
    alt_km: float = 0.0


@dataclass
class Pass:
    rise: datetime
    culmination: datetime
    set: datetime
    max_elevation: float
    rise_azimuth: float
    set_azimuth: float

    @property
    def duration(self) -> timedelta:
        return self.set - self.rise


def elevation(sat: Satellite, station: Station, times: list[datetime]) -> np.ndarray:
    az, el, _ = look_angles(sat.ecef(times), station.lat, station.lon, station.alt_km)
    return el


def _azimuth(sat: Satellite, station: Station, t: datetime) -> float:
    az, _, _ = look_angles(sat.ecef([t])[0], station.lat, station.lon, station.alt_km)
    return float(az)


def _refine_crossing(sat, station, t0, t1, min_el, tol_s=0.5) -> datetime:
    """Bisection for the moment elevation crosses ``min_el`` between t0 and t1."""
    above0 = elevation(sat, station, [t0])[0] >= min_el
    while (t1 - t0).total_seconds() > tol_s:
        mid = t0 + (t1 - t0) / 2
        if (elevation(sat, station, [mid])[0] >= min_el) == above0:
            t0 = mid
        else:
            t1 = mid
    return t0 + (t1 - t0) / 2


def _refine_peak(sat, station, t0, t1, tol_s=0.5) -> datetime:
    """Golden-section search for maximum elevation between t0 and t1."""
    g = (np.sqrt(5) - 1) / 2
    a, b = t0, t1
    while (b - a).total_seconds() > tol_s:
        c = b - (b - a) * g
        d = a + (b - a) * g
        ec, ed = elevation(sat, station, [c, d])
        if ec > ed:
            b = d
        else:
            a = c
    return a + (b - a) / 2


def find_passes(
    sat: Satellite,
    station: Station,
    start: datetime,
    hours: float = 24.0,
    min_elevation: float = 10.0,
    step_s: float = 30.0,
) -> list[Pass]:
    """All passes above ``min_elevation`` degrees in the window [start, start + hours]."""
    n = int(hours * 3600 / step_s) + 1
    times = [start + timedelta(seconds=i * step_s) for i in range(n)]
    el = elevation(sat, station, times)
    above = el >= min_elevation

    passes = []
    i = 0
    while i < n:
        if not above[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and above[j + 1]:
            j += 1
        # Skip passes cut off by the edges of the window.
        if i == 0 or j == n - 1:
            i = j + 1
            continue
        rise = _refine_crossing(sat, station, times[i - 1], times[i], min_elevation)
        set_ = _refine_crossing(sat, station, times[j], times[j + 1], min_elevation)
        peak = _refine_peak(sat, station, rise, set_)
        passes.append(
            Pass(
                rise=rise,
                culmination=peak,
                set=set_,
                max_elevation=float(elevation(sat, station, [peak])[0]),
                rise_azimuth=_azimuth(sat, station, rise),
                set_azimuth=_azimuth(sat, station, set_),
            )
        )
        i = j + 1
    return passes
