# Orbit Pass Predictor

[![CI](https://github.com/aniruddha-navale/orbit-pass-predictor/actions/workflows/ci.yml/badge.svg)](https://github.com/aniruddha-navale/orbit-pass-predictor/actions/workflows/ci.yml)

A small Python package and command-line tool that predicts when a satellite is visible from a ground station. It downloads current orbital elements (TLEs) from CelesTrak, propagates them with SGP4, converts positions from the TEME frame to Earth-fixed coordinates, and computes azimuth, elevation, range and pass times, with ground track and sky plots.

The reference-frame and pass-finding code is written from first principles and validated against published test vectors and against Skyfield, an established astronomy library.

## Live example: ISS over Luxembourg

GitHub Actions runs the tool every day against live CelesTrak data and commits the results to [`docs/live`](docs/live).

| Ground track (next 3 h) | Passes in the next 24 h |
| --- | --- |
| ![Ground track](docs/live/ground_track.png) | ![Sky plot](docs/live/sky_plot.png) |

Pass table: [`docs/live/passes.md`](docs/live/passes.md)

## Usage

```bash
pip install .

# ISS passes over Luxembourg in the next 24 hours (default station)
orbitpass --group stations --name "ISS (ZARYA)" --out results

# Any satellite and station, with a higher elevation mask
orbitpass --group weather --name "NOAA 19" --lat 48.85 --lon 2.35 --alt 0.05 --min-el 20 --hours 48

# Offline, from a local TLE file
orbitpass --tle-file my_satellites.tle --name "MY SAT" --start 2026-12-14T00:00:00
```

Example output:

```
| Rise (UTC)          | Set (UTC) | Duration | Max elevation | Rise az | Set az  |
| 2006-06-27 10:26:20 | 10:36:37  | 10m 16s  | 83.7 deg      | 13 deg  | 199 deg |
```

## How it works

```
CelesTrak TLE -> SGP4 (TEME position) -> rotate by GMST (Earth-fixed) -> station ENU frame
              -> azimuth / elevation / range -> scan + bisection -> rise, culmination, set
```

| Module | Responsibility |
| --- | --- |
| `satellite.py` | Parse 2- and 3-line TLEs, download from CelesTrak, propagate with SGP4 |
| `frames.py` | Julian date, GMST (IAU 1982), TEME to Earth-fixed, WGS84 geodetic conversions, look angles |
| `passes.py` | Scan elevation every 30 s, refine rise and set by bisection and culmination by golden-section search |
| `plots.py` | Ground track over Natural Earth coastlines, polar sky plot of each pass |
| `cli.py` | Command-line interface and Markdown pass table |

## Validation

| Check | Reference | Result |
| --- | --- | --- |
| SGP4 state of test satellite 00005 at epoch | Vallado et al. (2006), *Revisiting Spacetrack Report #3* | Agrees to < 2 cm |
| GMST at J2000.0 | 280.46061837 deg | Agrees to < 1e-6 deg |
| Geodetic to Earth-fixed and back | Round trip | Agrees to < 1 mm |
| Elevation and range from Luxembourg over 24 h | Skyfield | Within 0.003 deg and 60 m |
| Rise and set times of 5 passes | Skyfield `find_events` | Within 1 s |

All of these run as tests (`pytest`) on every push. The remaining difference to Skyfield comes from polar motion and the precise Earth rotation model, which this package deliberately leaves out because they are far below SGP4's own accuracy of about 1 km.

## Project layout

```
src/orbitpass/            the package
tests/                    unit and validation tests, with test TLEs in tests/data
docs/live/                latest live prediction, updated by CI
.github/workflows/ci.yml  tests on every push, daily live prediction
```

## Data sources

- Orbital elements: [CelesTrak](https://celestrak.org) GP data.
- Test cases: Vallado, D. A., Crawford, P., Hujsak, R., and Kelso, T. S. (2006). Revisiting Spacetrack Report #3. AIAA 2006-6753.
- Coastlines: [Natural Earth](https://www.naturalearthdata.com) 1:110m, public domain.

## Author

Aniruddha Navale, MSc Space Technologies and Business, University of Luxembourg. Built in December 2026.

## License

MIT, see [LICENSE](LICENSE).
