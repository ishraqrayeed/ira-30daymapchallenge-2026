"""Extract lake geometry and infer illustrative axes from the OSM lane footprints."""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import geopandas as gpd
import numpy as np
from shapely.geometry import LineString, Point, Polygon, box

ROOT = Path(__file__).resolve().parent
CRS = "+proj=tmerc +lat_0=61.181 +lon_0=-149.960 +datum=WGS84 +units=m +no_defs"
WATERWAYS = {
    "E–W": (1445312353, 4541, ((0, 1), (2, 3))),
    "N–S": (1445312351, 1930, ((0, 1), (2, 3))),
    "NW–SE": (1445312352, 1369, ((0, 3), (1, 2))),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("osm", type=Path)
    args = parser.parse_args()
    tree = ET.parse(args.osm)
    nodes = {int(n.attrib["id"]): (float(n.attrib["lon"]), float(n.attrib["lat"]))
             for n in tree.findall("node")}
    ways = {int(w.attrib["id"]): w for w in tree.findall("way")}

    def ring(way):
        return [nodes[int(n.attrib["ref"])] for n in ways[way].findall("nd")]

    hood = tree.find("relation[@id='2314121']")
    outer = hood.find("member[@role='outer']")
    inner = hood.findall("member[@role='inner']")
    ids = [int(outer.attrib["ref"]), 28610353, *(int(m.attrib["ref"]) for m in inner)]
    rings = {i: ring(i) for i in [*ids, *(v[0] for v in WATERWAYS.values())]}
    # Project the vertices instead of a polygon round-trip to retain footprint vertex order.
    projected = {i: list(gpd.GeoSeries.from_xy(*zip(*coords), crs=4326).to_crs(CRS))
                 for i, coords in rings.items()}
    def coords(way):
        return [(p.x, p.y) for p in projected[way]]

    island = Polygon(coords(539498271))
    lakes = [Polygon(coords(ids[0]), [coords(i) for i in ids[2:]]), Polygon(coords(28610353))]
    water = lakes[0].union(lakes[1])
    if not water.is_valid or water.geom_type != "Polygon" or water.intersects(island.representative_point()):
        raise ValueError("Expected connected water with an island cutout.")
    features = [("water", "Lake Hood and Lake Spenard", water, {}),
                ("island", "Gull Island", island, {"osm_way": 539498271})]
    for name, (way, feet, ends) in WATERWAYS.items():
        a, b = np.asarray(coords(way))[np.array(ends)].mean(axis=1)
        midpoint = (a+b)/2
        unit = (b-a)/np.linalg.norm(b-a)
        half = feet*.3048/2
        line = LineString([midpoint - unit*half, midpoint + unit*half])
        if not water.covers(line) or line.intersects(island):
            raise ValueError(f"The illustrative {name} axis crosses land.")
        features.append(("lane", name, line, {"published_ft": feet, "osm_way": way}))
        if name == "E–W":
            # Parameterize both paths along the same two points used to draw the white dashes.
            origin, finish = np.asarray(line.coords)
            forward = (finish-origin)/line.length
            wet_axis = LineString([origin-forward*1000,finish+forward*1000]).intersection(water)
            if wet_axis.geom_type != "LineString":
                raise ValueError("Expected one connected water crossing along the E–W axis.")
            shores = sorted(np.dot(np.asarray(wet_axis.coords)[[0,-1]]-origin,forward))
            west, east = shores
            touchdown, liftoff = west+42, east-61
            for point in (touchdown,liftoff):
                if not water.contains(Point(origin+forward*point)):
                    raise ValueError("The stroke transition must be in open water.")
            paths = [
                ("Landing", "Airborne", west-150, touchdown),
                ("Landing", "On water", touchdown, min(-18,touchdown+106)),
                ("Takeoff", "On water", line.length+18, liftoff),
                ("Takeoff", "Airborne", liftoff, east+155),
            ]
            for label, phase, first, last in paths:
                if last <= first:
                    raise ValueError(f"{label} segment must point east along the E–W axis.")
                segment = LineString([origin+forward*first,origin+forward*last])
                if phase == "On water" and not water.covers(segment):
                    raise ValueError(f"{label} water segment crosses land.")
                features.append(("flight", label, segment, {"phase": phase}))
    context_extent = water.buffer(162).difference(water).intersection(box(-1190,-715,1180,668))
    roads = {"Aircraft Drive", "Lakeshore Drive", "Floatplane Drive", "Aviation Avenue",
             "Enstrom Circle", "Vought Circle", "Lake Spenard Drive"}
    hangars = {539498279, 539498280, 539498284, 1422919859, 1442503883,
               1533734466, 1533737640, 1533737673}
    choices = []
    for way, item in ways.items():
        tags = {t.get("k"):t.get("v") for t in item.findall("tag")}
        if way in hangars or (tags.get("name") in roads and "highway" in tags):
            choices.append((way, "hangar" if way in hangars else "road"))
    if choices:
        context = gpd.GeoSeries(
            [LineString(ring(way)) for way,_ in choices], crs=4326,
        ).to_crs(CRS)
        for (way, kind), source in zip(choices,context):
            geom = (Polygon(source.coords) if kind == "hangar" else source).intersection(context_extent)
            for part in getattr(geom,"geoms",[geom]):
                if (kind == "hangar" and part.geom_type == "Polygon" and part.area>40
                    or kind == "road" and part.geom_type == "LineString" and part.length>8):
                    features.append((kind,kind,part,{"osm_way":way}))
    # Store RFC 7946 geometry. The renderer restores the local metric projection.
    result = gpd.GeoDataFrame(
        [{"kind":kind,"name":name,"geometry":geom,**props} for kind,name,geom,props in features],
        crs=CRS,
    ).to_crs(4326)
    geojson = json.loads(result.to_json(drop_id=True, na="drop"))
    geojson["source_sha256"] = hashlib.sha256(args.osm.read_bytes()).hexdigest()
    geojson["osm_versions"] = {str(i):ways[i].get("version") for i in sorted({*rings, *(way for way,_ in choices)})}
    geojson["osm_base_timestamp"] = tree.find("bounds").get("timestamp") if tree.find("bounds") is not None else None
    output = ROOT / "data" / "lake-hood.geojson"
    output.write_text(json.dumps(geojson,separators=(",",":"))+"\n")
    print(f"{len(features)} features. All three axes are inside the water mask.")


if __name__ == "__main__":
    main()
