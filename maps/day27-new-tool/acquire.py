"""Extract regional ADS-B positions from the public ADSB.exposed query service."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
import shutil

import duckdb
from pyproj import Geod

CACHE = Path(__file__).resolve().parents[2] / "data/raw/day27"
ATL = (-84.4277, 33.6407)
ENDPOINT = "https://kvzqttvc2n.eu-west-1.aws.clickhouse-staging.com/"
RUNWAYS = "https://davidmegginson.github.io/ourairports-data/runways.csv"


def download(url, destination):
    temporary = destination.with_suffix(".part")
    with urlopen(url, timeout=120) as response, temporary.open("wb") as output:
        shutil.copyfileobj(response, output)
    temporary.replace(destination)


def query(start, end, radius):
    from math import asinh, pi, radians, tan

    geod = Geod(ellps="WGS84")
    # Padded bounding rectangle enables index pruning; the great-circle predicate defines coverage.
    perimeter = [geod.fwd(*ATL, bearing, radius * 1000) for bearing in range(360)]
    scale = 2**32 - 1
    xs = [int(scale * (lon + 180) / 360) for lon, _, _ in perimeter]
    ys = [
        int(scale * (0.5 - asinh(tan(radians(lat))) / (2 * pi)))
        for _, lat, _ in perimeter
    ]
    return f"""SELECT icao, aircraft_flight AS callsign, toUnixTimestamp64Milli(time) AS epoch_ms,
       lat, lon, altitude AS altitude_ft, ground_speed AS speed_kt, track_degrees AS track_deg,
       vertical_rate AS vertical_fpm, source AS position_source,
       aircraft_true_heading AS true_heading
FROM planes_mercator
WHERE date BETWEEN '{start.date()}' AND '{end.date()}'
  AND time >= toDateTime64('{start:%Y-%m-%d %H:%M:%S}', 3, 'UTC')
  AND time < toDateTime64('{end:%Y-%m-%d %H:%M:%S}', 3, 'UTC')
  AND mercator_x BETWEEN {min(xs)-100000} AND {max(xs)+100000}
  AND mercator_y BETWEEN {min(ys)-100000} AND {max(ys)+100000}
  AND greatCircleDistance(lon, lat, {ATL[0]}, {ATL[1]}) <= {radius*1000}
  AND data_source = 'adsb.lol' AND altitude BETWEEN 500 AND 33000
FORMAT CSVWithNames"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default="2026-07-13T16:00:00")
    parser.add_argument("--end", default="2026-07-14T00:00:00")
    parser.add_argument("--radius", type=int, choices=(150, 250), default=250)
    args = parser.parse_args()
    start, end = [
        (
            datetime.fromisoformat(value).astimezone(timezone.utc)
            if datetime.fromisoformat(value).tzinfo
            else datetime.fromisoformat(value).replace(tzinfo=timezone.utc)
        )
        for value in (args.start, args.end)
    ]
    if start >= end:
        parser.error("--end must follow --start")
    CACHE.mkdir(parents=True, exist_ok=True)
    stem = f"{start:%Y%m%dT%H%M%S}-{end:%Y%m%dT%H%M%S}-{args.radius}km"
    csv = CACHE / f"{stem}.csv"
    parquet = CACHE / f"{stem}.parquet"
    sql = query(start, end, args.radius)
    if not csv.exists():
        download(ENDPOINT + "?" + urlencode({"user": "website", "query": sql}), csv)
    if not (CACHE / "runways.csv").exists():
        download(RUNWAYS, CACHE / "runways.csv")
    db = duckdb.connect()
    relation = db.read_csv(
        str(csv),
        dtype={"icao": "VARCHAR", "callsign": "VARCHAR", "position_source": "VARCHAR"},
    )
    if "epoch_ms" not in relation.columns or not relation.count("*").fetchall()[0][0]:
        raise SystemExit(f"No usable observations returned in {csv}")
    relation.write_parquet(str(parquet), compression="zstd")
    with csv.open("rb") as source:
        sha = hashlib.file_digest(source, "sha256").hexdigest()
    with (CACHE / "runways.csv").open("rb") as source:
        runway_sha = hashlib.file_digest(source, "sha256").hexdigest()
    parquet.with_suffix(".json").write_text(
        json.dumps(
            {
                "start_utc": start.isoformat(),
                "end_utc_exclusive": end.isoformat(),
                "radius_km": args.radius,
                "query": sql,
                "endpoint": ENDPOINT,
                "source": "adsb.lol via ADSB.exposed",
                "license": "ODbL-1.0",
                "csv_sha256": sha,
                "retrieved_utc": datetime.fromtimestamp(
                    csv.stat().st_mtime, timezone.utc
                ).isoformat(),
                "runways_source": RUNWAYS,
                "runways_sha256": runway_sha,
            },
            indent=2,
        )
        + "\n"
    )
    print(parquet)


if __name__ == "__main__":
    main()
