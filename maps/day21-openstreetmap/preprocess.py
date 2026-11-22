"""Build the November 18 NYC Ferry replay from pinned GTFS and OSM inputs."""
import argparse
from collections import Counter
from datetime import date
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
from pyproj import Transformer
from shapely import set_precision, union_all
from shapely.geometry import LineString, Point, Polygon, mapping, shape
from shapely.ops import linemerge, nearest_points, substring, transform

DAY = Path(__file__).resolve().parent
CACHE = DAY.parents[1] / "data/raw/day21-openstreetmap"
SERVICE_DAY = date(2026, 11, 18)
INITIAL_TIME = 8 * 3600 + 18 * 60
TO_METERS = Transformer.from_crs(4326, 32618, always_xy=True).transform
TO_LONLAT = Transformer.from_crs(32618, 4326, always_xy=True).transform
PATTERNS = {
    (87, 20, 8, 19, 18, 4, 17): ("Local", "ER"),
    (87, 20, 19, 4, 17): ("A", "ERA"),
    (87, 20, 8, 18, 17): ("B", "ERB"),
    (4, 17): ("Hunters Point shuttle", None),
    (87, 120, 17, 90, 25, 89, 113): ("Astoria", "AST"),
}
LABELS = {17: "East 34th St", 20: "Dumbo", 87: "Pier 11", 89: "Astoria",
          113: "East 90th St", 19: "N. Williamsburg", 120: "Navy Yard"}


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n")


def read_gtfs(path):
    with ZipFile(path) as archive:
        return {Path(name).stem: pd.read_csv(archive.open(name), dtype={"service_id": str})
                for name in archive.namelist() if name.endswith(".txt")}


def service_ids(tables, day):
    key = int(day.strftime("%Y%m%d"))
    calendar = tables.get("calendar")
    active = set()
    if calendar is not None:
        mask = calendar.start_date.le(key) & calendar.end_date.ge(key)
        mask &= calendar[day.strftime("%A").lower()].eq(1)
        active.update(calendar.loc[mask, "service_id"])
    exceptions = tables.get("calendar_dates", pd.DataFrame(columns=["date"]))
    for row in exceptions[exceptions.date.eq(key)].itertuples():
        if row.exception_type == 1:
            active.add(row.service_id)
        elif row.exception_type == 2:
            active.discard(row.service_id)
        else:
            raise ValueError(f"Unknown GTFS calendar exception {row.exception_type}")
    return active


def seconds(value):
    h, m, s = map(int, value.split(":"))
    if h < 0 or not (0 <= m < 60 and 0 <= s < 60):
        raise ValueError(f"Invalid GTFS time {value}")
    return 3600 * h + 60 * m + s


def coords(element):
    return [TO_METERS(node["lon"], node["lat"]) for node in element.get("geometry", [])]


def point(element):
    return Point(TO_METERS(element["lon"], element["lat"]))


def match_stops(line, stops, berths, max_offset):
    anchors = []
    for stop in stops:
        compatible = [p for p in berths if p.distance(stop) <= max_offset
                      and p.distance(line) < 0.5]
        target = min(compatible, key=stop.distance, default=stop)
        offset = line.project(target)
        if target.distance(line) > max_offset or (anchors and offset <= anchors[-1] + 1):
            raise ValueError("Path misses a scheduled pier or reaches piers out of order")
        anchors.append(offset)
    return anchors


def osm_path(elements, ref, direction, stops, navy_terminal):
    if ref is None:
        element = next(e for e in elements if e["type"] == "way" and
                       e.get("tags", {}).get("from") == "East 34th Street" and
                       e["tags"].get("to") == "Hunters Point South")
        members, berths = [element], []
    else:
        compass = ("southbound", "northbound")[direction]
        element = next(e for e in elements if e["type"] == "relation" and
                       e.get("tags", {}).get("ref") == ref and
                       e["tags"].get("direction") == compass)
        members = [m for m in element["members"] if m["type"] == "way" and coords(m)]
        berths = [point(m) for m in element["members"] if m["type"] == "node"
                  and m.get("role", "").startswith("stop") and "lon" in m]
    path, seams = [], []
    for member in members:
        section = coords(member)
        origin = Point(path[-1]) if path else stops[0]
        if origin.distance(Point(section[-1])) < origin.distance(Point(section[0])):
            section.reverse()
        gap = origin.distance(Point(section[0])) if path else 0
        if gap > 0.01:
            join = LineString([path[-1], section[0]])
            if gap > 20 or not navy_terminal.buffer(20).covers(join):
                raise ValueError(f"Disconnected OSM route ({gap:.1f} m)")
            seams.append({"terminal": "Brooklyn Navy Yard", "metres": round(gap, 1)})
        path.extend(section[1:] if path and not gap else section)
    return LineString(path), berths, seams, element["id"]


def verify_water(line, land):
    overlap = line.intersection(land).length
    if overlap > 1:
        raise ValueError(f"Path crosses {overlap:.1f} m of inland OSM land")


def route_geometry(elements, ref, direction, stops, shape_rows, land, navy_terminal):
    issues = []
    try:
        line, berths, seams, identifier = osm_path(elements, ref, direction, stops, navy_terminal)
        anchors = match_stops(line, stops, berths, 105)
        legs = [substring(line, a, b) for a, b in zip(anchors, anchors[1:])]
        for leg in legs:
            verify_water(leg, land)
        return legs, {"source": "OSM", "osm_id": identifier, "seams": seams,
                      "max_pier_offset_m": round(max(stop.distance(line.interpolate(anchor))
                                                   for stop, anchor in zip(stops, anchors)), 1)}
    except (ValueError, StopIteration) as exc:
        issues.append(str(exc) or "No matching OSM geometry")
    try:
        if not len(shape_rows):
            raise ValueError("Corresponding GTFS shape is absent")
        line = LineString([TO_METERS(r.shape_pt_lon, r.shape_pt_lat)
                           for r in shape_rows.itertuples()])
        anchors = match_stops(line, stops, [], 55)
        legs = [substring(line, a, b) for a, b in zip(anchors, anchors[1:])]
        for leg in legs:
            verify_water(leg, land)
        return legs, {"source": "GTFS", "reason": issues[0]}
    except ValueError as exc:
        raise ValueError(f"Unresolved geometry: {issues[0]}; {exc}") from exc


def encode(line):
    coordinates = list(line.coords)
    distances = [0.0]
    for start, end in zip(coordinates, coordinates[1:]):
        distances.append(distances[-1] + Point(start).distance(Point(end)))
    return [[round(lon, 7), round(lat, 7), round(distance, 3)]
            for (x, y), distance in zip(coordinates, distances)
            for lon, lat in [TO_LONLAT(x, y)]]


def time_label(value):
    h, remainder = divmod(value, 3600)
    m, s = divmod(remainder, 60)
    return f"{h:02}:{m:02}:{s:02}"


def display_routes(patterns):
    """Collapse parallel passes for display while leaving trip legs intact."""
    features = []
    corridor_width = 65  # metres; preserve larger departures from the trunk
    for route, primary in [("ER", "Local"), ("AS", "Astoria")]:
        candidates = [p for p in patterns if p["route"] == route]
        candidates.sort(key=lambda p: (p["name"] != primary, p["direction"] != 1))
        network = LineString()
        for pattern in candidates:
            paths = [transform(TO_METERS, LineString([v[:2] for v in leg]))
                     for leg in pattern["legs"]]
            if network.is_empty:
                network = union_all(paths)
                continue
            coverage = network.buffer(corridor_width)
            additions = []
            for path in paths:
                outside = path.difference(coverage)
                for branch in getattr(outside, "geoms", [outside]):
                    if branch.length < corridor_width:
                        continue
                    vertices = list(branch.coords)
                    for endpoint in (vertices[0], vertices[-1]):
                        point = Point(endpoint)
                        if point.distance(network) <= corridor_width + 0.5:
                            target = nearest_points(point, network)[1]
                            if not point.equals(target):
                                additions.append(LineString([point, target]))
                    additions.append(branch)
            network = union_all([network, *additions])
        merged = linemerge(network) if network.geom_type == "MultiLineString" else network
        for line in getattr(merged, "geoms", [merged]):
            coordinates = list(transform(TO_LONLAT, line).coords)
            # Stable south-to-north orientation for opposite rendering offsets.
            if (coordinates[0][1], coordinates[0][0]) > (coordinates[-1][1], coordinates[-1][0]):
                coordinates.reverse()
            features.append({"type": "Feature", "properties": {"route": route},
                             "geometry": mapping(LineString(coordinates))})
    return {"type": "FeatureCollection", "features": features}


def build(cache, output, service_day):
    tables = read_gtfs(cache / "gtfs.zip")
    services = service_ids(tables, service_day)
    trips = tables["trips"]
    trips = trips[trips.service_id.isin(services) & trips.route_id.isin(["ER", "AS"])]
    if trips.empty:
        raise ValueError(f"No selected service on {service_day}")
    times = tables["stop_times"].sort_values("stop_sequence").groupby("trip_id")
    stops = tables["stops"].set_index("stop_id")
    osm = json.loads((cache / "overpass.json").read_text())
    if osm.get("remark") or not osm["elements"]:
        raise ValueError("Incomplete Overpass response")
    elements = osm["elements"]
    land_data = json.loads((cache / "land.geojson").read_text())
    land = union_all([transform(TO_METERS, shape(f["geometry"])) for f in land_data["features"]])
    terminals, terminal_names = {}, {}
    for element in elements:
        if element.get("tags", {}).get("amenity") != "ferry_terminal":
            continue
        terminal_names[element["id"]] = element["tags"].get("name", "")
        if element["type"] == "node":
            terminals[element["id"]] = point(element)
        elif element["type"] == "way" and len(coords(element)) >= 4:
            terminals[element["id"]] = Polygon(coords(element)).buffer(0)
    navy_terminal = terminals[1088547063]
    shapes = tables["shapes"].sort_values("shape_pt_sequence")
    patterns, pattern_indices, audits, schedules, windows = [], {}, [], [], []
    dwell_count = 0
    used_stops = set()
    for trip in trips.sort_values("trip_id").itertuples():
        rows = times.get_group(trip.trip_id)
        ids = tuple(rows.stop_id)
        used_stops.update(ids)
        key = (trip.route_id, trip.direction_id, ids, trip.shape_id)
        if key not in pattern_indices:
            northbound_ids = ids if trip.direction_id == 1 else ids[::-1]
            label, ref = PATTERNS[northbound_ids]
            points = [Point(TO_METERS(stops.loc[i].stop_lon, stops.loc[i].stop_lat)) for i in ids]
            try:
                legs, audit = route_geometry(elements, ref, trip.direction_id, points,
                                              shapes[shapes.shape_id.eq(trip.shape_id)],
                                              land, navy_terminal)
            except ValueError as exc:
                raise ValueError(f"{label}, direction {trip.direction_id}: {exc}") from exc
            pattern_indices[key] = len(patterns)
            patterns.append({"route": trip.route_id, "name": label, "direction": trip.direction_id,
                             "stops": ids, "legs": [encode(leg) for leg in legs]})
            audits.append({"pattern": label, "direction": trip.direction_id,
                           "shape_id": int(trip.shape_id), **audit})
        arrivals = [seconds(t) for t in rows.arrival_time]
        departures = [seconds(t) for t in rows.departure_time]
        if (any(a > b for a, b in zip(arrivals, departures))
                or any(a >= b for a, b in zip(departures, arrivals[1:]))):
            raise ValueError(f"Nonmonotonic times for trip {trip.trip_id}")
        schedules.append([trip.trip_id, pattern_indices[key], arrivals, departures])
        windows.append((departures[0], arrivals[-1]))
        dwell_count += sum(a < b for a, b in zip(arrivals[1:-1], departures[1:-1]))
    totals = Counter(patterns[trip[1]]["route"] for trip in schedules)
    pattern_totals = Counter(patterns[trip[1]]["name"] for trip in schedules)
    events = sorted({t for pair in windows for t in pair})
    counts = [sum(start <= t < end for start, end in windows) for t in events]
    peak = max(counts)
    peak_start = counts.index(peak)
    maximum = max(end for _, end in windows)
    pier_data = []
    for i in sorted(used_stops):
        row = stops.loc[i]
        gtfs = Point(TO_METERS(row.stop_lon, row.stop_lat))
        # Pier 11 hosts several operators at adjacent berths. Match its named
        # terminal instead of the closer IKEA shuttle stop.
        candidates = [identifier for identifier in terminals
                      if i != 87 or "Pier 11" in terminal_names[identifier]]
        osm_id = min(candidates, key=lambda identifier: terminals[identifier].distance(gtfs))
        distance = terminals[osm_id].distance(gtfs)
        if distance > 125:
            raise ValueError(f"Scheduled stop {i} has no nearby mapped ferry terminal")
        pier_data.append({"id": i, "name": row.stop_name, "label": LABELS.get(i, ""),
                          "coordinates": [row.stop_lon, row.stop_lat]})
        audits.append({"stop": i, "osm_terminal": osm_id, "distance_m": round(distance, 1)})

    vertices = [vertex for p in patterns for leg in p["legs"] for vertex in leg]
    extent = [[min(v[0] for v in vertices) - 0.004, min(v[1] for v in vertices) - 0.003],
              [max(v[0] for v in vertices) + 0.004, max(v[1] for v in vertices) + 0.003]]
    output.mkdir(parents=True, exist_ok=True)
    write(output / "replay.json", {"date": service_day.isoformat(), "start": min(t for t, _ in windows),
                                 "end": maximum, "initial": INITIAL_TIME, "extent": extent,
                                 "patterns": patterns, "trips": schedules, "piers": pier_data})
    write(output / "routes.geojson", display_routes(patterns))
    # Validate against the fine coastline above, then simplify only the display layer.
    for f in land_data["features"]:
        f["geometry"] = mapping(set_precision(shape(f["geometry"]).simplify(0.000022), 0.000001))
    write(output / "land.geojson", land_data)
    (output / "streets.geojson").write_bytes((cache / "streets.geojson").read_bytes())
    qa = {
        "date": service_day.isoformat(), "services": sorted(services),
        "gtfs_version": str(tables["feed_info"].iloc[0].feed_version),
        "gtfs_coverage": [int(tables["feed_info"].iloc[0][k])
                          for k in ("feed_start_date", "feed_end_date")],
        "gtfs_sha256": hashlib.sha256((cache / "gtfs.zip").read_bytes()).hexdigest(),
        "overpass_timestamp": osm["osm3s"]["timestamp_osm_base"],
        "overpass_sha256": hashlib.sha256((cache / "overpass.json").read_bytes()).hexdigest(),
        "trip_totals": dict(totals), "pattern_totals": dict(pattern_totals),
        "peak": peak, "peak_intervals": [[time_label(t), time_label(events[i + 1])]
                                          for i, t in enumerate(events[:-1]) if counts[i] == peak],
        "initial_time": time_label(INITIAL_TIME),
        "initial_count": sum(a <= INITIAL_TIME < b for a, b in windows),
        "first_departure": time_label(events[0]), "last_arrival": time_label(maximum),
        "intermediate_dwell_intervals": dwell_count,
        "after_midnight_trips": sum(b >= 86400 for _, b in windows),
        "geometry": audits[:len(patterns)], "terminal_matches": audits[len(patterns):],
        "unresolved_gaps": [],
    }
    write(output.parent / "map.qa.json", qa)
    print(json.dumps(qa, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--output", type=Path, default=DAY / "assets")
    parser.add_argument("--date", type=date.fromisoformat, default=SERVICE_DAY)
    args = parser.parse_args()
    build(args.cache, args.output, args.date)
