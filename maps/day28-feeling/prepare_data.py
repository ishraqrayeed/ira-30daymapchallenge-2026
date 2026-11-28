"""Prepare Day 28 from a Geofabrik Bangladesh PBF and Day 3's analytical union."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import unicodedata

import osmium
from pyproj import Transformer
from shapely import make_valid, wkb
from shapely.geometry import LineString, Point, box, shape
from shapely.ops import transform, unary_union
from shapely.strtree import STRtree

DAY = Path(__file__).resolve().parent
BOUNDARY = DAY.parent / "day03-polygons/dhaka_city_boundary.geojson"
PROJECT = Transformer.from_crs(4326, 32646, always_xy=True).transform
ROADS = {"motorway", "trunk", "primary", "secondary", "tertiary",
         "residential", "unclassified", "living_street"}


def mosque(tags):
    return tags.get("building") == "mosque" or (
        tags.get("amenity") == "place_of_worship" and tags.get("religion") == "muslim"
    )


def water(tags):
    return tags.get("water") in {"river", "canal", "lake", "reservoir"} or (
        tags.get("natural") == "water" and tags.get("water") != "pond"
    ) or tags.get("waterway") == "riverbank"


def parts(geometry, kind):
    if geometry.geom_type == kind:
        yield geometry
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from parts(part, kind)


class Extract(osmium.SimpleHandler):
    def __init__(self, bounds):
        super().__init__()
        self.bounds = bounds
        self.clip = box(*bounds)
        self.factory = osmium.geom.WKBFactory()
        self.mosques = []
        self.lines = {"streets": [], "arteries": [], "channels": []}
        self.water = []

    def nearby(self, refs):
        west, south, east, north = self.bounds
        return any(node.location.valid() and west <= node.lon <= east and south <= node.lat <= north
                   for node in refs)

    def save_mosque(self, osm_type, osm_id, tags, geometry):
        names = [value for key, value in tags if key == "name" or key.startswith("name:")]
        self.mosques.append((f"{osm_type}/{osm_id}", names, transform(PROJECT, geometry)))

    def node(self, node):
        if mosque(node.tags) and self.clip.covers(Point(node.lon, node.lat)):
            self.save_mosque("node", node.id, node.tags, Point(node.lon, node.lat))

    def way(self, way):
        highway = way.tags.get("highway", "").removesuffix("_link")
        channel = way.tags.get("waterway") in {"river", "canal"}
        if (highway not in ROADS and not channel) or not self.nearby(way.nodes):
            return
        coords = [(node.lon, node.lat) for node in way.nodes if node.location.valid()]
        if len(coords) < 2:
            return
        layer = "channels" if channel else (
            "arteries" if highway in {"motorway", "trunk", "primary", "secondary", "tertiary"}
            else "streets"
        )
        self.lines[layer].append(LineString(coords))

    def area(self, area):
        tags = area.tags
        is_mosque, is_water = mosque(tags), water(tags)
        if not (is_mosque or is_water) or not any(self.nearby(ring) for ring in area.outer_rings()):
            return
        geom = make_valid(wkb.loads(self.factory.create_multipolygon(area), hex=True))
        polygons = list(parts(geom, "Polygon"))
        if not polygons:
            return
        geom = unary_union(polygons)
        if is_mosque:
            self.save_mosque("way" if area.from_way() else "relation", area.orig_id(), tags, geom)
        if is_water:
            self.water.append(geom)


def names_for(names):
    keys = {re.sub(r"[\W_]+", "", unicodedata.normalize("NFC", name).casefold()) for name in names}
    return keys - {"", "mosque", "masjid", "jamemosque", "জমমসজদ", "মসজদ"}


def deduplicate(records, boundary):
    placed = []
    for osm_id, names, geom in records:
        anchor = geom if geom.geom_type == "Point" else geom.representative_point()
        if boundary.covers(anchor):
            placed.append((osm_id, names_for(names), geom, anchor))
    placed.sort(key=lambda record: (
        record[2].geom_type == "Point", -record[2].area,
        not record[0].startswith("relation/"), record[0]
    ))
    tree = STRtree([entry[2] for entry in placed])
    rejected = {}
    kept = []
    for index, (osm_id, names, geom, anchor) in enumerate(placed):
        if index in rejected:
            continue
        kept.append((osm_id, anchor))
        for candidate in tree.query(geom.buffer(25)):
            if candidate <= index or candidate in rejected:
                continue
            other_id, other_names, other, other_anchor = placed[candidate]
            same_name = bool(names & other_names)
            if other.geom_type == "Point":
                duplicate = geom.covers(other) or (same_name and geom.distance(other) <= 25)
            else:
                overlap = geom.intersection(other).area / min(geom.area, other.area)
                duplicate = overlap >= 0.7 or (same_name and geom.covers(other_anchor))
            if duplicate:
                rejected[candidate] = {"removed": other_id, "kept": osm_id}
    return kept, list(rejected.values()), len(placed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pbf", type=Path)
    args = parser.parse_args()
    with osmium.io.Reader(str(args.pbf)) as reader:
        snapshot = reader.header().get("osmosis_replication_timestamp")
    with args.pbf.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    boundary = transform(PROJECT, unary_union([
        shape(f["geometry"]) for f in json.loads(BOUNDARY.read_text())["features"]
    ]))
    # Deliberately include surroundings to the right of the editorial title block.
    extract = Extract((90.16, 23.625, 90.63, 23.945))
    extract.apply_file(str(args.pbf), locations=True)
    sites, duplicates, inside = deduplicate(extract.mosques, boundary)

    def coordinates(sequence):
        return [[round(x, 1), round(y, 1)] for x, y in sequence]

    def polygons(geom):
        return [[coordinates(poly.exterior.coords), *[coordinates(ring.coords) for ring in poly.interiors]]
                for poly in parts(geom, "Polygon")]

    layers = {}
    for layer, geometries in extract.lines.items():
        layers[layer] = [coordinates(line.coords) for geom in geometries
                         for line in parts(transform(PROJECT, geom.intersection(extract.clip))
                                           .simplify(7), "LineString") if line.length >= 15]
    wet = unary_union([transform(PROJECT, geom.intersection(extract.clip)) for geom in extract.water])
    area = boundary.area / 2_589_988.110336
    data = {
        "boundary": polygons(boundary),
        "water": polygons(wet.simplify(6, preserve_topology=True)),
        **layers,
        "mosques": [[osm_id, *coordinates([point.coords[0]])[0]] for osm_id, point in sites],
    }
    qa = {
        "osm_snapshot": snapshot, "pbf_sha256": digest,
        "boundary": str(BOUNDARY.relative_to(DAY.parent.parent)),
        "measurement_crs": "EPSG:32646",
        "count": len(sites), "area_sq_mi": area, "density_per_sq_mi": len(sites) / area,
        "inside_before_deduplication": inside, "duplicates": duplicates,
        "kept_by_type": dict(Counter(osm_id.split("/")[0] for osm_id, _ in sites)),
    }
    (DAY / "map-data.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
    (DAY / "map.qa.json").write_text(json.dumps(qa, indent=2) + "\n")
    print({key: value for key, value in qa.items() if key != "duplicates"})


if __name__ == "__main__":
    main()
