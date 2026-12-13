"""Ground track and sky plots."""

from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .frames import look_angles  # noqa: E402
from .passes import Pass, Station  # noqa: E402
from .satellite import Satellite  # noqa: E402

COASTLINE_URL = (
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/"
    "geojson/ne_110m_coastline.geojson"
)
CACHE = Path.home() / ".cache" / "orbitpass" / "ne_110m_coastline.geojson"


def coastlines() -> list[np.ndarray]:
    """Natural Earth 1:110m coastlines (public domain), downloaded once and cached.

    Returns an empty list when offline, so plots still work without a map.
    """
    try:
        if not CACHE.exists():
            CACHE.parent.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve(COASTLINE_URL, CACHE)
        features = json.loads(CACHE.read_text())["features"]
    except (OSError, ValueError, KeyError):
        return []
    lines = []
    for feature in features:
        geom = feature["geometry"]
        parts = [geom["coordinates"]] if geom["type"] == "LineString" else geom["coordinates"]
        lines.extend(np.asarray(part) for part in parts)
    return lines


def ground_track(sat: Satellite, station: Station, start: datetime, hours: float, path: str):
    """Plot the sub-satellite point over ``hours`` with the station marked."""
    n = int(hours * 60) + 1
    times = [start + timedelta(minutes=i) for i in range(n)]
    lat, lon, _ = sat.subpoint(times)

    # Break the line where it wraps around the antimeridian.
    jumps = np.where(np.abs(np.diff(lon)) > 180)[0] + 1
    fig, ax = plt.subplots(figsize=(10, 5))
    for line in coastlines():
        ax.plot(line[:, 0], line[:, 1], color="0.6", lw=0.6)
    for seg_lat, seg_lon in zip(np.split(lat, jumps), np.split(lon, jumps)):
        ax.plot(seg_lon, seg_lat, color="#1f77b4", lw=1)
    ax.plot(lon[0], lat[0], "o", color="#1f77b4", label="Start of window")
    ax.plot(station.lon, station.lat, "*", color="#d62728", ms=14, label=station.name)
    ax.set_xlim(-180, 180)
    ax.set_ylim(-90, 90)
    ax.set_xticks(range(-180, 181, 60))
    ax.set_yticks(range(-90, 91, 30))
    ax.grid(alpha=0.3)
    ax.set_xlabel("Longitude (deg)")
    ax.set_ylabel("Latitude (deg)")
    ax.set_title(f"{sat.name} ground track, {hours:g} h from {start:%Y-%m-%d %H:%M} UTC")
    ax.legend(loc="lower left", fontsize=9, framealpha=0.9)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def sky_plot(sat: Satellite, station: Station, passes: list[Pass], path: str):
    """Polar plot of each pass as seen from the station (centre = zenith)."""
    fig = plt.figure(figsize=(6.5, 6.5))
    ax = fig.add_subplot(projection="polar")
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    ax.set_rlim(0, 90)
    ax.set_rticks([0, 30, 60, 90], labels=["90", "60", "30", "0"])

    for p in passes:
        n = max(int(p.duration.total_seconds() // 10), 2)
        times = [p.rise + (p.set - p.rise) * k / n for k in range(n + 1)]
        az, el, _ = look_angles(sat.ecef(times), station.lat, station.lon, station.alt_km)
        ax.plot(np.deg2rad(az), 90 - el, lw=1.5, label=f"{p.rise:%d %b %H:%M} ({p.max_elevation:.0f} deg)")

    ax.set_title(f"{sat.name} passes over {station.name}\n(radius = elevation, centre = overhead)")
    if passes:
        ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1.0), frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
