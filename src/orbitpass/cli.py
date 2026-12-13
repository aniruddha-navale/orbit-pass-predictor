"""Command-line interface: predict passes of a satellite over a ground station."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from .passes import Station, find_passes
from .plots import ground_track, sky_plot
from .satellite import fetch_celestrak, parse_tle


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="orbitpass", description=__doc__)
    src = p.add_mutually_exclusive_group()
    src.add_argument("--group", default="stations", help="CelesTrak group to download (default: stations)")
    src.add_argument("--tle-file", type=Path, help="Read TLEs from a local file instead")
    p.add_argument("--name", default="ISS (ZARYA)", help="Satellite name as it appears in the TLE file")
    p.add_argument("--station-name", default="Luxembourg")
    p.add_argument("--lat", type=float, default=49.6116, help="Station latitude, degrees north")
    p.add_argument("--lon", type=float, default=6.1319, help="Station longitude, degrees east")
    p.add_argument("--alt", type=float, default=0.3, help="Station altitude, km")
    p.add_argument("--hours", type=float, default=24.0, help="Prediction window, hours")
    p.add_argument("--min-el", type=float, default=10.0, help="Minimum elevation, degrees")
    p.add_argument("--start", help="Start time in UTC, ISO format (default: now)")
    p.add_argument("--out", type=Path, help="Folder for figures and the pass table")
    return p


def format_table(passes) -> str:
    rows = [
        "| Rise (UTC) | Set (UTC) | Duration | Max elevation | Rise az | Set az |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for p in passes:
        minutes, seconds = divmod(int(p.duration.total_seconds()), 60)
        rows.append(
            f"| {p.rise:%Y-%m-%d %H:%M:%S} | {p.set:%H:%M:%S} | {minutes}m {seconds:02d}s "
            f"| {p.max_elevation:.1f} deg | {p.rise_azimuth:.0f} deg | {p.set_azimuth:.0f} deg |"
        )
    return "\n".join(rows)


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    sats = parse_tle(args.tle_file.read_text()) if args.tle_file else fetch_celestrak(args.group)
    matches = [s for s in sats if s.name.strip().upper() == args.name.strip().upper()]
    if not matches:
        raise SystemExit(f"Satellite '{args.name}' not found ({len(sats)} satellites loaded)")
    sat = matches[0]

    start = (
        datetime.fromisoformat(args.start).replace(tzinfo=timezone.utc)
        if args.start
        else datetime.now(timezone.utc).replace(microsecond=0)
    )
    station = Station(args.station_name, args.lat, args.lon, args.alt)
    passes = find_passes(sat, station, start, args.hours, args.min_el)

    header = (
        f"{sat.name} (NORAD {sat.norad_id}), TLE epoch {sat.epoch:%Y-%m-%d %H:%M} UTC\n"
        f"Station {station.name} ({station.lat:.4f} N, {station.lon:.4f} E, {station.alt_km:.2f} km), "
        f"{args.hours:g} h from {start:%Y-%m-%d %H:%M} UTC, elevation >= {args.min_el:g} deg\n"
    )
    table = format_table(passes)
    print(header)
    print(table if passes else "No passes in this window.")

    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        ground_track(sat, station, start, min(args.hours, 3.0), str(args.out / "ground_track.png"))
        sky_plot(sat, station, passes, str(args.out / "sky_plot.png"))
        (args.out / "passes.md").write_text(header.replace("\n", "  \n") + "\n" + table + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
