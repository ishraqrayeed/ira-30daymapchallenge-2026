"""Compile independently digitized sketches into synthetic MapLibre coordinates."""
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
from pyproj import Transformer
from shapely import make_valid
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import transform

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/processed"
EXTENT = (518, 768, 803, 1065)
CLIP = box(*EXTENT)
# Plan-image frames registered by hand to the regional illustration.
FRAMES = {
    "world": (1, 1, 0, 0),
    "castle": (.15, .15, 596, 851),
    "town": (.1, .1, 783, 624.4),
}
POLYGONS = {
    "buildings": {"building": "yes"},
    "greenhouses": {"building": "greenhouse"},
    "residential": {"landuse": "residential"},
    "water": {"natural": "water"},
    "woodland": {"natural": "wood"},
    "grassland": {"natural": "grassland"},
    "gardens": {"leisure": "garden"},
    "sports": {"leisure": "pitch", "sport": "quidditch"},
    "courtyards": {"area": "yes", "highway": "pedestrian", "surface": "paving_stones"},
}
LINES = {
    "roads": {"highway": "service"},
    "footpaths": {"highway": "footway"},
    "railways": {"railway": "rail"},
    "bridges": {"bridge": "yes", "highway": "footway", "layer": "1"},
    "waterways": {"waterway": "stream"},
    "walls": {"barrier": "wall"},
    "building_lines": {"detail": "architectural"},
}
POINTS = {
    "Hogwarts Castle": {"historic": "castle"},
    "Forbidden Forest": {"natural": "wood"},
    "Black Lake": {"natural": "water", "water": "lake"},
    "Quidditch Pitch": {"leisure": "pitch", "sport": "quidditch"},
    "Hogsmeade": {"place": "village"},
    "Hogsmeade Station": {"railway": "station"},
    "Ollivanders": {"shop": "wand"},
    "Honeydukes": {"shop": "confectionery"},
    "The Three Broomsticks": {"amenity": "pub"},
    "Hog's Head": {"amenity": "pub"},
}
PROJECT = Transformer.from_crs(3857, 4326, always_xy=True)


def display(x, y):
    # Local planar units are arbitrary. One unit maps to 24 synthetic Mercator
    # meters purely for rendering, with the frame centered numerically at 0,0.
    return PROJECT.transform((np.asarray(x) - 682) * 24, (841.5 - np.asarray(y)) * 24)


def matching_parts(geometry, geometry_type):
    if geometry.is_empty:
        return
    if geometry.geom_type == geometry_type:
        yield geometry
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from matching_parts(part, geometry_type)


def round_corners(points):
    """Inset regional polygon corners slightly without changing topology."""
    previous = np.roll(points, 1, axis=0)
    following = np.roll(points, -1, axis=0)
    return np.stack((.82 * points + .18 * previous, .82 * points + .18 * following), axis=1).reshape(-1, 2)


def round_stream(points, junctions):
    """Round only local stream bends and retain endpoints and shared vertices."""
    result = [points[0]]
    for index, middle in enumerate(points[1:-1], 1):
        if tuple(middle) in junctions:
            result.append(middle)
            continue
        entry = .78 * middle + .22 * points[index - 1]
        exit_point = .78 * middle + .22 * points[index + 1]
        for step in np.linspace(0, 1, 6):
            result.append((1 - step)**2 * entry + 2 * step * (1 - step) * middle + step**2 * exit_point)
    result.append(points[-1])
    return result


def main():
    layers = {layer: [] for layer in (*POLYGONS, *LINES, "poi", "places")}
    repairs = []
    sketch = (ROOT / "data/sketch.txt").read_text().splitlines()
    stream_vertices = [vertex for line in sketch if line.startswith("waterways|world|")
                       for vertex in line.split("|")[3].split()]
    vertices, counts = np.unique(stream_vertices, return_counts=True)
    junctions = {tuple(map(float, vertex.split(",")))
                 for vertex, count in zip(vertices, counts) if count > 1}
    for row, line in enumerate(sketch, 1):
        if not line or line.startswith("#"):
            continue
        layer, frame, name, vertices = line.split("|")
        if frame == "town" or layer == "railways" or name == "Railway viaduct":
            continue
        sx, sy, dx, dy = FRAMES[frame]
        points = np.array([tuple(map(float, vertex.split(","))) for vertex in vertices.split()])
        points = points * [sx, sy] + [dx, dy]
        if layer in POLYGONS:
            geometry = Polygon(points)
            if layer in {"water", "woodland", "grassland", "sports", "residential"}:
                rounded = Polygon(round_corners(points))
                if rounded.is_valid:
                    geometry = rounded
            tags = POLYGONS[layer].copy()
        elif layer in LINES:
            if layer == "waterways":
                points = round_stream(points, junctions)
            geometry = LineString(points)
            tags = LINES[layer].copy()
        else:
            geometry = Point(points[0])
            tags = POINTS.get(name, {}).copy()
        if layer == "water" and name == "Black Lake":
            tags["water"] = "lake"
        if layer == "gardens" and name == "Flying Class Lawn":
            tags = {"landuse": "grass"}
        if not geometry.is_valid:
            repairs.append(row)
        clipped = make_valid(geometry).intersection(CLIP)
        for index, part in enumerate(matching_parts(clipped, geometry.geom_type)):
            if not part.is_simple or not part.is_valid:
                raise ValueError(f"Invalid geometry at sketch line {row}")
            projected = transform(display, part)
            if projected.is_empty or not projected.is_valid:
                raise ValueError(f"Invalid display geometry at sketch line {row}")
            layers[layer].append({
                "feature_id": f"{row}-{index}", "name": name, "reference_frame": frame,
                "accuracy": "approximate", **tags, "geometry": projected,
            })
    OUTPUT.mkdir(parents=True, exist_ok=True)
    counts = {}
    for name, records in layers.items():
        if not records:
            (OUTPUT / f"{name}.geojson").unlink(missing_ok=True)
            continue
        frame = gpd.GeoDataFrame(records, geometry="geometry", crs=4326)
        counts[name] = len(frame)
        (OUTPUT / f"{name}.geojson").write_text(frame.to_json(drop_id=True, na="drop") + "\n")
    west, south = display(EXTENT[0], EXTENT[3])
    east, north = display(EXTENT[2], EXTENT[1])
    # Check connectivity in the exported geometry as well as the source frame.
    def point(x, y):
        return Point(*display(x, y))

    junctions = {
        "castle approach": ((613, 876), ("roads", "footpaths")),
        "south exit bridge": ((660, 1026), ("bridges", "footpaths")),
        "south trail": ((652, 1040), ("bridges", "footpaths")),
        "north trail junction": ((665, 827), ("roads", "footpaths")),
        "north approach bridge": ((626, 865), ("roads", "bridges")),
        "north stream confluence": ((646, 780), ("waterways",)),
    }
    for name, (location, expected) in junctions.items():
        for layer in expected:
            if not any(row["geometry"].distance(point(*location)) < 1e-8 for row in layers[layer]):
                raise ValueError(f"Disconnected {name}: {layer}")
    (OUTPUT / "manifest.json").write_text(json.dumps({
        "bounds": [[west, south], [east, north]], "layers": counts, "repaired_sketch_rows": repairs,
        "checked_junctions": list(junctions),
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
