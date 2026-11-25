"""Generate the fictional day and its spatially joined clock states."""
import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import CRS, Transformer
from shapely import LineString, Point, Polygon, box, make_valid
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/processed"
TIMELINE = [
    [0,0], [.8,0], [1.9,374], [3,443], [3.32,455], [3.95,456],
    [4.42,500], [4.55,501], [5.18,502], [6.2,808], [7,810],
    [11.3,856], [12.2,925], [13.55,1034], [13.72,1035], [14.35,1036],
    [15.82,1089], [16,1090], [16.63,1091], [18.7,1439], [20,1439],
]
# [output duration, first and last presentation time], with cuts across quiet hours.
VIDEO_CLIPS = [[4, 3.22, 4.32], [8.75, 6.65, 11.58], [1.75, 11.58, 11.58],
               [4.6, 13.59, 14.67], [.9, 14.67, 14.67]]
DAY = datetime(1995, 2, 16, tzinfo=timezone.utc)
PEOPLE = ["Arthur", "Molly", "Bill", "Charlie", "Percy", "Fred", "George", "Ron", "Ginny"]
HAND_LENGTHS = dict(zip(PEOPLE, [1.59, 1.57, 1.48, 1.44, 1.40, 1.30, 1.30, 1.22, 1.16]))
DIAL = ["Mortal Peril", "Travelling", "Work", "Prison", "School", "Hospital", "Home", "Lost"]
PRIORITY = {"Hospital": 0, "Prison": 1, "Home": 2, "School": 3, "Work": 4}
CRS_LOCAL = CRS.from_proj4("+proj=lcc +lat_1=32 +lat_2=60 +lat_0=47 +lon_0=12 +datum=WGS84 +units=m")
PROJECT = Transformer.from_crs(4326, CRS_LOCAL, always_xy=True)
UNPROJECT = Transformer.from_crs(CRS_LOCAL, 4326, always_xy=True)
PLACES = {
    "burrow": ("The Burrow", -3.28, 50.76, 450, "Home", ("Arthur", "Molly", "Percy"), "Devon"),
    "hogwarts": ("Hogwarts", -4.42, 56.92, 1200, "School", ("Fred", "George", "Ron", "Ginny"), "Scottish Highlands"),
    "ministry": ("Ministry of Magic", -0.12, 51.50, 650, "Work", ("Arthur", "Percy"), "London"),
    "bill-home": ("Bill’s quarters", 31.125, 29.986, 240, "Home", ("Bill",), "Egypt"),
    "egypt": ("Gringotts field site", 31.144, 29.978, 780, "Work", ("Bill",), "Egypt"),
    "charlie-home": ("Charlie’s quarters", 24.15, 45.54, 260, "Home", ("Charlie",), "Romania"),
    "reserve": ("Romanian Dragon Reserve", 25.60, 45.64, 1600, "Work", ("Charlie",), "Romania"),
}
STARTS = {"Arthur": "burrow", "Molly": "burrow", "Bill": "bill-home", "Charlie": "charlie-home",
          "Percy": "burrow", **dict.fromkeys(PEOPLE[5:], "hogwarts")}
TRIPS = {
    "Arthur": [(455, 456, "ministry", "Apparition"), (1035, 1036, "burrow", "Apparition")],
    "Percy": [(501, 502, "ministry", "Floo Network"), (1090, 1091, "burrow", "Floo Network")],
    "Bill": [(374, 402, "egypt", "Walking"), (926, 954, "bill-home", "Walking")],
    "Charlie": [(412, 453, "reserve", "Broomstick"), (980, 1021, "charlie-home", "Broomstick")],
}
ZONE = {"Bill": "Africa/Cairo", "Charlie": "Europe/Bucharest"}


def place_frames():
    rows = []
    for key, (name, lon, lat, radius, category, members, region) in PLACES.items():
        rows.append(dict(place_id=key, name=name, category=category, members=",".join(members),
                         description=f"Representative placement in {region}", region=region,
                         fictional_placement=True, radius_m=radius, geometry=Point(*PROJECT.transform(lon, lat))))
    points = gpd.GeoDataFrame(rows, crs=CRS_LOCAL)
    boundaries = points.copy()
    boundaries.geometry = [point.buffer(radius) for point, radius in zip(points.geometry, points.radius_m)]
    return points, boundaries


def hazard_frames(points):
    """Eight half-open intervals with surveyed-style projected coordinates."""
    reserve = points.set_index("place_id").geometry["reserve"]
    offsets = np.array([[-730, -350], [-310, -880], [430, -960], [1110, -470],
                        [1260, 260], [430, 770], [-390, 690], [-900, 180]])
    cuts = [810, 814, 820, 826, 832, 838, 844, 850, 856]
    growth = [.61, .76, .94, 1.12, 1.05, .92, .76, .62]
    rows = []
    for start, end, size in zip(cuts, cuts[1:], growth):
        ring = offsets * size + [reserve.x + 180, reserve.y + 30]
        rows.append(dict(hazard_id="reserve-escape", hazard_type="Escaped dragon",
                         start_minute=start, end_minute=end,
                         start_timestamp=(DAY + timedelta(minutes=start)).isoformat(),
                         end_timestamp=(DAY + timedelta(minutes=end)).isoformat(),
                         severity="Mortal Peril", threatened="Charlie",
                         geometry=Polygon(ring)))
    return gpd.GeoDataFrame(rows, crs=CRS_LOCAL)


def apply_hazards(result, hazards):
    """Combine geographic intersections with validity time and named threat."""
    hits = gpd.sjoin(result, hazards, how="inner", predicate="intersects")
    active = hits[
        (hits.start_minute <= hits.minute) & (hits.minute < hits.end_minute)
        & (hits.person == hits.threatened) & (hits.severity == "Mortal Peril")
    ].sort_values("hazard_id")
    active = active.loc[~active.index.duplicated()]
    result = result.join(active.hazard_id)
    result.loc[result.hazard_id.notna(), "category"] = "Mortal Peril"
    return result


def classify(positions, boundaries):
    """Include points on an edge. Resolve eligible matches by category and stable ID."""
    right = boundaries[["place_id", "category", "members", "geometry"]]
    joined = gpd.sjoin(positions, right, how="left", predicate="intersects")
    eligible = joined[joined.apply(
        lambda row: pd.notna(row.place_id) and (not row.members or row.person in row.members.split(",")),
        axis=1,
    )].copy()
    eligible["priority"] = eligible.category.map(PRIORITY)
    best = eligible.sort_values(["priority", "place_id"]).loc[lambda frame: ~frame.index.duplicated()]
    result = positions.join(best[["place_id", "category"]])
    result.loc[result.category.isna() & result.moving, "category"] = "Travelling"
    result["category"] = result.category.fillna("Unresolved")
    result.loc[result.context == "Lost", "category"] = "Lost"
    result.loc[result.context == "Mortal Peril", "category"] = "Mortal Peril"
    return result


def trip_path(origin, destination, mode):
    x0, y0 = origin.coords[0]
    x1, y1 = destination.coords[0]
    curvature = .07 if mode == "Broomstick" else .12
    return LineString([(x0, y0), ((x0 + x1) / 2 - (y1 - y0) * curvature,
                                   (y0 + y1) / 2 + (x1 - x0) * curvature), (x1, y1)])


def positions_for_day(points):
    centers = points.set_index("place_id").geometry
    rows, traces = [], []
    for name in PEOPLE:
        place = STARTS[name]
        trips = TRIPS.get(name, [])
        arcs = []
        for start, end, target, mode in trips:
            route = trip_path(centers[place], centers[target], mode) if mode in {"Walking", "Broomstick"} else None
            arcs.append((start, end, place, target, mode, route))
            if route:
                traces.append(dict(person=name, start=start, end=end, mode=mode, geometry=route))
            place = target
        for minute in range(1440):
            place, origin_id, target_id, mode, point = STARTS[name], None, None, None, None
            for start, end, origin, target, transport, route in arcs:
                if minute >= end:
                    place = target
                elif minute >= start:
                    origin_id, target_id, mode = origin, target, transport
                    if route:
                        point = route.interpolate((minute - start) / (end - start), normalized=True)
                    break
                else:
                    break
            moving = mode is not None
            if not moving:
                point = centers[place]
            moment = DAY + timedelta(minutes=minute)
            rows.append(dict(person=name, person_id=name.lower(), minute=minute, timestamp=moment.isoformat(),
                             local_timestamp=moment.astimezone(ZoneInfo(ZONE.get(name, "Europe/London"))).isoformat(),
                             moving=moving, mode=mode, context="", origin=origin_id, destination=target_id,
                             geometry=point))
    return gpd.GeoDataFrame(rows, crs=CRS_LOCAL), gpd.GeoDataFrame(traces, crs=CRS_LOCAL)


def web_point(point):
    return [round(point.x, 2), round(point.y, 2)] if point else None


def export_map(source):
    world = gpd.read_file(source)
    # Preclip in geographic space, avoiding edges that wrap across the
    # Lambert projection's antimeridian when projecting the worldwide source.
    outer_region = box(-36, 19, 54, 72)
    world = world[world.intersects(outer_region)].copy()
    world.geometry = world.geometry.map(make_valid).intersection(outer_region)
    world = world.to_crs(CRS_LOCAL)
    extent = (-2030000, -2150000, 2330000, 1435000)
    frame = box(*extent)
    polygons = [make_valid(geometry).intersection(frame)
                for geometry in world.geometry if geometry.intersects(frame)]
    land = unary_union(polygons).simplify(1600, preserve_topology=True)

    def svg_polygon(geometry):
        if geometry.geom_type == "Polygon":
            rings = [geometry.exterior, *geometry.interiors]
            return "".join("M" + " ".join(f"{x:.0f},{-y:.0f}" for x, y in ring.coords) + "Z" for ring in rings)
        if hasattr(geometry, "geoms"):
            return "".join(svg_polygon(part) for part in geometry.geoms)
        return ""

    return {"viewBox": [extent[0], -extent[3], extent[2]-extent[0], extent[3]-extent[1]],
            "land": svg_polygon(land), "countries": [svg_polygon(p) for p in polygons]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--world", type=Path, default=ROOT.parents[0] / "day12-power/data/world.geojson")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    points, buffers = place_frames()
    positions, traces = positions_for_day(points)
    hazards = hazard_frames(points)
    joined = apply_hazards(classify(positions, buffers), hazards)
    if (joined.category == "Unresolved").any() or len(joined) != 1440 * len(PEOPLE):
        raise ValueError("Unexpected unresolved or missing whereabouts in the published day")
    if set(joined.loc[joined.category == "Mortal Peril", "person"]) != {"Charlie"}:
        raise ValueError("The incident should threaten only Charlie")
    events, states = [], {}
    for name in PEOPLE:
        selected = joined[joined.person == name]
        for row in selected[selected.category.ne(selected.category.shift())].itertuples():
            events.append(dict(person=name, minute=row.minute, timestamp=row.timestamp,
                               category=row.category, place=row.place_id if isinstance(row.place_id, str) else None))
        # Compress consecutive identical positions. Keep per-minute physical route samples.
        frames, prior = [], None
        for row in selected.itertuples():
            state = [row.category, row.place_id if isinstance(row.place_id, str) else None,
                     web_point(row.geometry), row.mode, row.origin, row.destination]
            if state != prior:
                frames.append([row.minute, *state])
                prior = state
        states[name] = frames
    events.sort(key=lambda event: (event["minute"], PEOPLE.index(event["person"])))
    for name, table in (("locations", points), ("geofences", buffers), ("trajectories", traces), ("hazards", hazards)):
        (OUT / f"{name}.geojson").write_text(table.to_crs(4326).to_json(drop_id=True) + "\n")
    coords = joined.to_crs(4326).geometry
    csv = pd.DataFrame(joined.drop(columns="geometry"), index=joined.index)
    csv["longitude"], csv["latitude"] = coords.x, coords.y
    csv.to_csv(OUT / "family_positions.csv", index=False)
    places = {row.place_id: {"name": row.name, "point": web_point(row.geometry),
                            "radius": row.radius_m, "region": row.region}
              for row in points.itertuples()}
    angles = {name: {} for name in PEOPLE}
    for slot, category in enumerate(DIAL):
        occupants = [name for name in PEOPLE if any(
            event["person"] == name and event["category"] == category for event in events)]
        span = .42 if category == "Travelling" else .715
        pitch = min(.222, span / max(1, len(occupants) - 1))
        for index, name in enumerate(occupants):
            angles[name][category] = float(2 * np.pi * slot / len(DIAL) +
                                          (index - (len(occupants) - 1) / 2) * pitch)
    metadata = {"date": "1995-02-16", "time_zone": "Europe/London", "time_basis": "GMT",
                "projection": CRS_LOCAL.to_string(), "people": PEOPLE, "dial": DIAL,
                "places": places, "hand_lengths": HAND_LENGTHS, "hand_angles": angles, "poster_minute": 831,
                "hazards": [{"start": row.start_minute, "end": row.end_minute,
                             "ring": [[round(x, 2), round(y, 2)] for x, y in row.geometry.exterior.coords]}
                            for row in hazards.itertuples()], "duration_seconds": TIMELINE[-1][0], "timeline": TIMELINE, "video_clips": VIDEO_CLIPS,
                "scenario": "Imagined school day and dragon incident during the 1994–95 school year."}
    for name, payload in (("clock_states", states), ("clock_events", events),
                          ("simulation_metadata", metadata), ("atlas", export_map(args.world))):
        (OUT / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{len(joined)} whereabouts · {len(events)} category events · {len(buffers)} magical domains")


if __name__ == "__main__":
    main()
