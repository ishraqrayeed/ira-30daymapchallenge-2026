# Why Planes Fly in Circles

*The invisible waiting rooms above Atlanta*

30DayMapChallenge 2026 · Day 27 · New Tool

When thunderstorms disrupt Atlanta arrivals, where do aircraft wait in the air,
and what do those paths look like? The study reconstructs historical ADS-B
trajectories around Hartsfield–Jackson Atlanta International Airport (ATL) with
MovingPandas and screens them for likely airborne holding. The
[feasibility report](FEASIBILITY.md) documents the selected date and visual review.

## Reproduce the diagnostics

From the repository root, using Python 3.11 or newer:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r maps/day27-new-tool/requirements.txt
python maps/day27-new-tool/acquire.py
python maps/day27-new-tool/analyze.py data/raw/day27/20260713T160000-20260714T000000-250km.parquet
python maps/day27-new-tool/diagnostics.py data/raw/day27/20260713T160000-20260714T000000-250km-r250 --profiles 99
```

The default extract covers July 13, 2026, 16:00–24:00 UTC within 250 km of
33.6407° N, 84.4277° W. Acquisition and analysis accept `--radius 150` or
`--radius 250`. For another window, pass `--start` and `--end` in ISO 8601.
The acquisition script caches CSV, compressed Parquet and the extraction
manifest under ignored `data/raw/day27/`. Analysis caches the cleaned arrival
points, flight-length and duration metrics, per-event metrics, and QA counts in
a sibling subdirectory. Diagnostic PNGs are saved under `diagnostics/`.

## Method

- DuckDB loads and filters the extract, retaining six-character ICAO ADS-B
  positions and one deterministic row per aircraft and timestamp. The
  extraction altitude envelope is 500–33,000 ft. The hold detector uses
  3,000–30,000 ft, and lower observations supply evidence of runway approaches.
- GeoPandas and PyProj project observations and the five ATL runway centerlines
  into a local azimuthal equidistant CRS centered on ATL. MovingPandas groups
  trajectories by aircraft, with breaks on changed callsigns and implausible
  links. Its ObservationGapSplitter separates observations more than five
  minutes apart. Eligible tracks need at least 30 observations and three minutes
  after splitting, and collection segments must cover more than 1 km.
- A likely arrival descends from 2,300–5,500 ft to at most 1,650 ft within 1.6 km
  of an ATL runway and within 9 km of the airport reference point. The preceding
  inbound leg must approach the airport and align to the runway within 17°.
  This screens out ordinary departures, overflights and nearby airports. It may
  miss interrupted and incomplete approaches, and it does not establish flight
  plans or landing clearance.
- MovingPandas clips arrival trajectories to a circular region and filters the
  observation period. It calculates course, speed, path length, and duration.
  The detector uses the resulting projected trajectories and excludes the last
  45 seconds before the first qualifying low approach point. It uses a
  10-second analytical grid within observed spans, with no interpolation across
  gaps above 35 seconds.
- A candidate circuit lasts 105–540 seconds and turns through 315°–405°,
  with at least 86% of absolute angular change contributing to the net turn.
  The endpoints return within 3.2 km and 16% of path length. Circuit windows
  have an altitude spread of at most 1,300 ft and mean path speed of 130–420 kt.
  Nearby windows of the same turn direction can join across a short interval
  when their combined footprint stays localized. The join permits a 2,500 ft
  altitude spread to accommodate descent between circuits. All values are
  configurable in `holds.Thresholds`.
- Event metrics use recorded positions within the detected interval. Distance
  is path length flown within the interval. Mean speed is distance divided by
  elapsed time. Mean altitude is time-weighted and the center is the
  length-weighted path centroid. Circuit count is estimated from net rotation.
  Confidence is a geometric score using closure, turn consistency, altitude
  stability and closeness to a complete revolution. It has no probabilistic
  calibration.

## Sources

- Aircraft observations © adsb.lol, accessed through the public read-only
  ADSB.exposed ClickHouse query endpoint. Database terms are ODbL 1.0.
  [adsb.lol data](https://www.adsb.lol/) · [ADSB.exposed query implementation](https://github.com/ClickHouse/adsb.exposed) · [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)
- Runway endpoint data come from the public-domain OurAirports dataset.
  [Runway source](https://github.com/davidmegginson/ourairports-data)
- The FAA thunderstorm advisory establishes the period of potential airborne
  holding. Individual pilot or controller instructions are absent from ADS-B.
  [FAA advisory 082](https://www.fly.faa.gov/adv/adv_otherdis?adv_date=07132026&advn=82)

## Replay and exports

The map replays 136 likely ATL arrivals with 47,820 observations inside the
approved 17:50–19:45 UTC window (1:50–3:45 PM EDT). It highlights 11 visually
reviewed suspected holding intervals. DAL131 appears with the ordinary
arrivals because its flagged interval includes a less certain descent entry.
DAL1704's 21.4-minute flagged interval is annotated alongside three other
examples. Altitudes in callouts are time-weighted averages rounded to 50 ft.

Aircraft silhouettes point along the local recorded path. Position between
samples is linearly interpolated only within continuous runs with gaps of
35 seconds or less. All eligible paths share a single clock. The 28-second
video includes 23 seconds of moving historical time (300×), an opening fade
and a 4.2-second closing still. The 3840 × 2160 poster uses the same
closing composition with the running clock removed.

State boundaries reuse [U.S. Census 2024 cartographic boundaries](https://www2.census.gov/geo/tiger/GENZ2024/shp/)
processed for [Day 13](../day13-interactions/README.md). State lines, graticule
and airport geometry use the same ATL-centered projection as the tracks. The
five runway centerlines are drawn at map scale. Barlow fonts
are provided under the [SIL Open Font License](fonts/BARLOW-OFL.txt).

Render with FFmpeg available on PATH:

```sh
python maps/day27-new-tool/render.py data/raw/day27/20260713T160000-20260714T000000-250km-r250
python scripts/preview_map.py --directory maps/day27-new-tool
python scripts/build_pages.py
```

- [4K MP4](output/why-planes-fly-in-circles.mp4)
- [4K PNG poster](output/why-planes-fly-in-circles.png)
- [Presentation page](index.html)
