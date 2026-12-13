"""Time and reference-frame conversions.

SGP4 returns positions in the TEME frame. To compare them with a point on
the ground we rotate TEME into an Earth-fixed frame using Greenwich Mean
Sidereal Time (polar motion is neglected, which is well below the accuracy
of SGP4 itself), then express the satellite in the station's local
East-North-Up frame.
"""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np

# WGS84 ellipsoid
WGS84_A = 6378.137  # equatorial radius, km
WGS84_F = 1 / 298.257223563
WGS84_E2 = WGS84_F * (2 - WGS84_F)


def julian_date(t: datetime) -> float:
    """Julian date of a timezone-aware datetime (UTC is assumed if naive)."""
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    t = t.astimezone(timezone.utc)
    unix = t.timestamp()
    return unix / 86400.0 + 2440587.5


def gmst(jd_ut1) -> np.ndarray:
    """Greenwich Mean Sidereal Time in radians (IAU 1982 model, Vallado eq. 3-47)."""
    t = (np.asarray(jd_ut1, dtype=float) - 2451545.0) / 36525.0
    seconds = (
        67310.54841
        + (876600.0 * 3600.0 + 8640184.812866) * t
        + 0.093104 * t**2
        - 6.2e-6 * t**3
    )
    return np.mod(np.deg2rad(seconds / 240.0), 2 * np.pi)


def teme_to_ecef(r_teme, jd_ut1) -> np.ndarray:
    """Rotate TEME position vectors (km, shape (..., 3)) into the Earth-fixed frame."""
    r = np.asarray(r_teme, dtype=float)
    theta = gmst(jd_ut1)
    c, s = np.cos(theta), np.sin(theta)
    x = c * r[..., 0] + s * r[..., 1]
    y = -s * r[..., 0] + c * r[..., 1]
    return np.stack([x, y, r[..., 2]], axis=-1)


def geodetic_to_ecef(lat_deg: float, lon_deg: float, alt_km: float = 0.0) -> np.ndarray:
    """WGS84 geodetic coordinates to an Earth-fixed position vector in km."""
    lat, lon = np.deg2rad(lat_deg), np.deg2rad(lon_deg)
    n = WGS84_A / np.sqrt(1 - WGS84_E2 * np.sin(lat) ** 2)
    return np.array(
        [
            (n + alt_km) * np.cos(lat) * np.cos(lon),
            (n + alt_km) * np.cos(lat) * np.sin(lon),
            (n * (1 - WGS84_E2) + alt_km) * np.sin(lat),
        ]
    )


def ecef_to_geodetic(r_ecef) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Earth-fixed vectors (km, shape (..., 3)) to WGS84 latitude, longitude (deg) and altitude (km)."""
    r = np.asarray(r_ecef, dtype=float)
    x, y, z = r[..., 0], r[..., 1], r[..., 2]
    lon = np.arctan2(y, x)
    p = np.hypot(x, y)
    lat = np.arctan2(z, p * (1 - WGS84_E2))
    for _ in range(6):  # converges to sub-millimetre in a few iterations
        n = WGS84_A / np.sqrt(1 - WGS84_E2 * np.sin(lat) ** 2)
        alt = p / np.cos(lat) - n
        lat = np.arctan2(z, p * (1 - WGS84_E2 * n / (n + alt)))
    n = WGS84_A / np.sqrt(1 - WGS84_E2 * np.sin(lat) ** 2)
    alt = p / np.cos(lat) - n
    return np.rad2deg(lat), np.rad2deg(lon), alt


def look_angles(r_sat_ecef, lat_deg: float, lon_deg: float, alt_km: float = 0.0):
    """Azimuth (deg, from north, clockwise), elevation (deg) and range (km) from a station."""
    r = np.asarray(r_sat_ecef, dtype=float)
    rho = r - geodetic_to_ecef(lat_deg, lon_deg, alt_km)
    lat, lon = np.deg2rad(lat_deg), np.deg2rad(lon_deg)

    east = -np.sin(lon) * rho[..., 0] + np.cos(lon) * rho[..., 1]
    north = (
        -np.sin(lat) * np.cos(lon) * rho[..., 0]
        - np.sin(lat) * np.sin(lon) * rho[..., 1]
        + np.cos(lat) * rho[..., 2]
    )
    up = (
        np.cos(lat) * np.cos(lon) * rho[..., 0]
        + np.cos(lat) * np.sin(lon) * rho[..., 1]
        + np.sin(lat) * rho[..., 2]
    )
    rng = np.sqrt(east**2 + north**2 + up**2)
    az = np.mod(np.rad2deg(np.arctan2(east, north)), 360.0)
    el = np.rad2deg(np.arcsin(up / rng))
    return az, el, rng
