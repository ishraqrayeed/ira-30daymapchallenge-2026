"""Extract a local street/coastline basemap from an OSM PBF."""
import argparse
import json
from pathlib import Path

import osmium
from shapely import STRtree, intersection, set_precision, union_all
from shapely.geometry import LineString, Point, box, mapping
from shapely.ops import polygonize

BBOX = (-74.085, 40.635, -73.85, 40.85)
HIGHWAYS = {
    "motorway", "trunk", "primary", "secondary", "tertiary", "residential",
    "unclassified", "living_street",
}


def write(path, value):
    path.write_text(json.dumps(value, separators=(",", ":"), ensure_ascii=False) + "\n")


def feature(geometry, **properties):
    return {"type": "Feature", "geometry": mapping(geometry), "properties": properties}


def collection(features):
    return {"type": "FeatureCollection", "features": list(features)}


class Extract(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.bounds = box(*BBOX)
        self.coast = []
        self.roads = []
    def way(self, way):
        tags = way.tags
        coast = tags.get("natural") == "coastline"
        road = tags.get("highway") in HIGHWAYS and tags.get("tunnel") != "yes"
        if not (coast or road):
            return
        coords = [(node.lon, node.lat) for node in way.nodes if node.location.valid()]
        if len(coords) < 2:
            return
        xmin, ymin, xmax, ymax = BBOX
        if (max(x for x, y in coords) < xmin or min(x for x, y in coords) > xmax
                or max(y for x, y in coords) < ymin or min(y for x, y in coords) > ymax):
            return
        if coast:
            self.coast.append(LineString(coords))
        if road:
            geometry = LineString(coords).intersection(self.bounds).simplify(0.000012)
            if geometry.geom_type in {"LineString", "MultiLineString"} and not geometry.is_empty:
                self.roads.append(feature(set_precision(geometry, 0.000001)))

    def export(self, cache):
        # OSM coastline is directed with land on the left. Label the faces of the
        # clipped coastline using small offsets on both sides of each way.
        boundaries = [intersection(line, self.bounds, grid_size=0.0000001)
                      for line in self.coast]
        faces = list(polygonize(union_all([self.bounds.boundary, *boundaries], grid_size=0.0000001)))
        votes = [0] * len(faces)
        index = STRtree(faces)
        for line in self.coast:
            for (x, y), (xx, yy) in zip(line.coords, list(line.coords)[1:]):
                dx, dy = xx - x, yy - y
                length = (dx * dx + dy * dy) ** 0.5
                if not length:
                    continue
                for side in (1, -1):
                    point = Point((x + xx) / 2 - side * dy / length * 0.000003,
                                  (y + yy) / 2 + side * dx / length * 0.000003)
                    for i in index.query(point, predicate="within"):
                        votes[i] += side
        land = [face for face, vote in zip(faces, votes) if vote > 0]
        if not land or not any(vote < 0 for vote in votes):
            raise ValueError("Could not separate land and water using the OSM coastline")
        write(cache / "land.geojson", collection(feature(face) for face in land))
        write(cache / "streets.geojson", collection(self.roads))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pbf", type=Path)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    extract = Extract()
    extract.apply_file(str(args.pbf), locations=True, idx="flex_mem")
    extract.export(args.cache)
