"""Reconstruct ATL arrivals and screen their approach tracks for holding."""

import argparse
from datetime import timedelta
import json
from pathlib import Path

import duckdb
import geopandas as gpd
import movingpandas as mpd
import numpy as np
import pandas as pd
from pyproj import Transformer
from shapely.geometry import LineString, Point

from acquire import ATL, CACHE
from holds import detect

CRS = f"+proj=aeqd +lat_0={ATL[1]} +lon_0={ATL[0]} +datum=WGS84 +units=m"
EVENT_COLUMNS = [
    "flight_id",
    "icao",
    "callsign",
    "start_utc",
    "end_utc",
    "duration_s",
    "distance_km",
    "mean_altitude_ft",
    "mean_speed_kt",
    "center_x",
    "center_y",
    "center_lon",
    "center_lat",
    "circuits",
    "direction",
    "score",
    "confidence",
]


def read_runways():
    table = pd.read_csv(CACHE / "runways.csv", low_memory=False)
    table = table.loc[table.airport_ident.eq("KATL") & table.closed.eq(0)]
    coordinates = [
        "le_longitude_deg",
        "le_latitude_deg",
        "he_longitude_deg",
        "he_latitude_deg",
    ]
    project = Transformer.from_crs(4326, CRS, always_xy=True)
    return [
        LineString([project.transform(lon1, lat1), project.transform(lon2, lat2)])
        for lon1, lat1, lon2, lat2 in table[coordinates]
        .dropna()
        .itertuples(index=False, name=None)
    ]


def approach_end(track, runways):
    df = track.df
    # The low point may be on the runway or immediately outside its threshold.
    for timestamp, row in df.loc[
        df.altitude_ft.le(1650) & df.airport_m.le(9000)
    ].iterrows():
        runway = min(runways, key=lambda line: line.distance(row.geometry))
        if runway.distance(row.geometry) > 1600:
            continue
        final = df.loc[timestamp - pd.Timedelta(seconds=180) : timestamp]
        earlier = final.loc[final.altitude_ft.between(2300, 5500)]
        if earlier.empty or len(final) < 4:
            continue
        origin = earlier.iloc[-1]
        approach = np.array([row.x - origin.x, row.y - origin.y])
        axis = np.diff(np.asarray(runway.coords), axis=0)[0]
        length = np.linalg.norm(approach)
        if not 2400 <= length <= 24000:
            continue
        alignment = abs(approach @ axis) / (length * np.linalg.norm(axis))
        if (
            alignment >= np.cos(np.radians(17))
            and origin.airport_m > row.airport_m + 1000
        ):
            return timestamp
    return None


def load_observations(path):
    db = duckdb.connect()
    db.execute("SET TimeZone = 'UTC'")
    counts = (
        db.execute(
            """
        SELECT count(*) AS extracted, count(DISTINCT icao) AS identifiers,
               count(*) FILTER (WHERE callsign IS NULL OR trim(callsign) = '') AS empty_callsign,
               count(*) FILTER (WHERE vertical_fpm IS NULL OR vertical_fpm = 0) AS zero_or_null_vertical_rate,
               count(*) FILTER (WHERE true_heading IS NULL OR true_heading = 0) AS zero_or_null_true_heading,
               count(*) FILTER (WHERE track_deg IS NULL OR track_deg = 0) AS zero_or_null_track,
               count(*) FILTER (WHERE speed_kt IS NULL OR speed_kt = 0) AS zero_or_null_speed,
               count(*) FILTER (WHERE altitude_ft BETWEEN 3000 AND 30000) AS core_altitude_rows,
               to_timestamp(min(epoch_ms) / 1000.0) AS first_utc,
               to_timestamp(max(epoch_ms) / 1000.0) AS last_utc
        FROM read_parquet(?)
    """,
            [str(path)],
        )
        .df()
        .iloc[0]
        .to_dict()
    )
    frame = db.execute(
        """
        SELECT *, make_timestamp_ms(epoch_ms) AS utc
        FROM read_parquet(?)
        WHERE position_source = 'adsb_icao' AND regexp_full_match(icao, '[a-f0-9]{6}')
          AND isfinite(lat) AND isfinite(lon) AND lat BETWEEN -90 AND 90 AND lon BETWEEN -180 AND 180
          AND altitude_ft BETWEEN 500 AND 33000 AND speed_kt BETWEEN 0 AND 650
        QUALIFY row_number() OVER (
            PARTITION BY icao, epoch_ms ORDER BY coalesce(length(trim(callsign)), 0) DESC,
            altitude_ft, lat, lon, speed_kt, track_deg, vertical_fpm, true_heading, callsign
        ) = 1
        ORDER BY icao, utc
    """,
        [str(path)],
    ).df()
    counts["valid_unique_adsb"] = len(frame)
    return frame, counts


def reconstruct(frame):
    geo = gpd.GeoDataFrame(
        frame, geometry=gpd.points_from_xy(frame.lon, frame.lat), crs=4326
    ).to_crs(CRS)
    geo["x"], geo["y"] = geo.geometry.x, geo.geometry.y
    geo["airport_m"] = np.hypot(geo.x, geo.y)
    groups = geo.groupby("icao", sort=False)
    elapsed = groups.utc.diff().dt.total_seconds()
    delta_x, delta_y = groups.x.diff(), groups.y.diff()
    jump = np.hypot(delta_x, delta_y).gt(elapsed * 360 + 50)
    callsign = geo.callsign.replace("", np.nan)
    previous = callsign.groupby(geo.icao).ffill().groupby(geo.icao).shift()
    changed = callsign.notna() & previous.notna() & callsign.ne(previous)
    # Break on a discontinuity or changed flight identifier instead of bridging it.
    geo["block"] = geo.icao + "-" + (jump | changed).cumsum().astype(str)
    collection = mpd.TrajectoryCollection(
        geo, traj_id_col="block", t="utc", min_length=1000
    )
    split = mpd.ObservationGapSplitter(collection).split(gap=timedelta(minutes=5))
    return split, int(jump.sum()), int(changed.sum())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path)
    parser.add_argument("--radius", type=int, choices=(150, 250), default=250)
    args = parser.parse_args()
    output = args.observations.parent / f"{args.observations.stem}-r{args.radius}"
    output.mkdir(exist_ok=True)
    raw, counts = load_observations(args.observations)
    runways = read_runways()
    if len(runways) != 5:
        raise SystemExit(f"Expected five ATL runway centerlines, found {len(runways)}")
    flights, jumps, changes = reconstruct(raw)
    counts.update(
        reconstructed_tracks=len(flights),
        implausible_links_split=jumps,
        callsign_changes_split=changes,
    )
    eligible = [
        flight
        for flight in flights
        if len(flight.df) >= 30 and flight.get_duration().total_seconds() >= 180
    ]
    counts["eligible_tracks"] = len(eligible)
    arrivals = []
    flight_records = []
    for flight in eligible:
        end = approach_end(flight, runways)
        if end is None:
            continue
        arrivals.append(flight.get_segment_between(flight.get_start_time(), end))
    counts["likely_arrivals_before_clip"] = len(arrivals)
    collection = mpd.TrajectoryCollection(arrivals)
    clipped = collection.clip(
        Point(0, 0).buffer(args.radius * 1000, quad_segs=64), point_based=True
    )
    start, end = raw.utc.min(), raw.utc.max()
    clipped = clipped.get_segments_between(start, end)
    clipped.add_speed(name="derived_mps")
    clipped.add_direction(name="derived_track")
    events, positions = [], []
    inverse = Transformer.from_crs(CRS, 4326, always_xy=True)
    for track in clipped:
        if len(track.df) < 10:
            continue
        df = track.df.copy()
        if not (df.altitude_ft.le(1650) & df.airport_m.le(9000)).any():
            continue
        # Split detector inputs again at sparse intervals to avoid interpolating a turn across holes.
        identity = df.icao.iloc[0]
        callsign = df.callsign.replace("", np.nan).mode()
        callsign = None if callsign.empty else str(callsign.iloc[0])
        flight_id = track.id
        flight_records.append(
            dict(
                flight_id=flight_id,
                icao=identity,
                callsign=callsign,
                duration_s=track.get_duration().total_seconds(),
                distance_km=track.get_length() / 1000,
            )
        )
        positions.append(df.drop(columns="geometry").assign(flight_id=flight_id))
        for event in detect(df.loc[: df.index[-1] - pd.Timedelta(seconds=45)]):
            lon, lat = inverse.transform(event["center_x"], event["center_y"])
            events.append(
                dict(
                    flight_id=flight_id,
                    icao=identity,
                    callsign=callsign,
                    center_lon=lon,
                    center_lat=lat,
                    **event,
                )
            )
    holds = pd.DataFrame(events, columns=EVENT_COLUMNS).sort_values(
        "score", ascending=False
    )
    holds.to_csv(output / "events.csv", index=False)
    pd.DataFrame(flight_records).to_csv(output / "flights.csv", index=False)
    if not positions:
        raise SystemExit("No landing trajectories passed ATL screening")
    arrival_points = pd.concat(positions).rename_axis("utc").reset_index()
    arrival_points.to_parquet(output / "arrivals.parquet", index=False)
    intervals = (
        arrival_points.groupby("flight_id").utc.diff().dt.total_seconds().dropna()
    )
    counts.update(
        likely_atl_arrivals=len(positions),
        suspected_events=len(events),
        strong_geometry=int(holds.confidence.eq("strong geometry").sum()),
        holding_aircraft=int(holds.icao.nunique()),
        arrival_sampling_seconds=intervals.quantile([0.05, 0.5, 0.95, 0.99]).to_dict(),
        gaps_over_35s=int(intervals.gt(35).sum()),
        radius_km=args.radius,
    )
    (output / "qa.json").write_text(json.dumps(counts, indent=2, default=str) + "\n")
    print(output)
    print(json.dumps(counts, indent=2, default=str))


if __name__ == "__main__":
    main()
