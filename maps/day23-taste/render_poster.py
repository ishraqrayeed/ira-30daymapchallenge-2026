"""Render the Day 23 poster from the atlas data and a Geofabrik Bangladesh PBF."""
import argparse
import json
import re
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as effects
import matplotlib.pyplot as plt
import numpy as np
import osmium
import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from matplotlib.patches import Circle, PathPatch, Rectangle
from matplotlib.transforms import Affine2D
from prettymaps.draw import plot_gdf
from pyproj import Transformer
from shapely import LineString, MultiPolygon, Point, Polygon, box, from_wkb, make_valid
from shapely.geometry import shape
from shapely.ops import transform, unary_union
from shapely.prepared import prep
from svgpath2mpl import parse_path

ROOT = Path(__file__).resolve().parent
PAPER, BUILDING, RIVER = "#FFF0D2", "#D99A78", "#1B6872"
RED, GOLD, INK = "#C83238", "#F4B942", "#25263B"
LAND = "#F1DDBA"
ANGLE = 58
MAP_WIDTH, MAP_HEIGHT = 2200, 2475
WEST, SOUTH, NORTH = -1810, -1590, 2470
CROP = (WEST, SOUTH, WEST + (NORTH - SOUTH) * MAP_WIDTH / MAP_HEIGHT, NORTH)
PROJECT = Transformer.from_crs(4326, 32646, always_xy=True)
ORIGIN = PROJECT.transform(90.407, 23.714)
ROTATE = Affine2D().rotate_deg(-ANGLE).get_matrix()[:2, :2]
# Manual positions keep the closest venues distinct. All coordinates here are offsets
# in rotated projected metres. A dot and a short leader retain each displaced anchor.
ICON_OFFSETS = {
    "haji": (17, 52), "hanif": (53, -18), "bismillah": (-35, -47),
    "alauddin": (-32, 32),
}
LABEL_OFFSETS = {
    "madina": (51, 0), "royal": (68, 0), "aftab": (48, 0),
    "nirob": (-49, 0), "alauddin": (-67, 30), "nurani": (-48, -33),
    "ananda": (44, 33), "kolkata": (46, 4), "nanna": (-55, 5),
    "shomsher": (67, 53), "manik": (-50, -44), "haji": (61, 10),
    "hanif": (59, -10), "bismillah": (-58, -22),
    "jagannath": (49, 0), "beauty": (66, 31), "star": (-48, -29),
    "makhan": (47, -33), "cafe": (45, 30), "boarding": (51, -21),
    "jhunu": (67, 5), "buddhu": (51, 4),
}


def coords(lon, lat):
    x, y = PROJECT.transform(lon, lat)
    return (x - ORIGIN[0]) * ROTATE[0, 0] + (y - ORIGIN[1]) * ROTATE[0, 1], (
        (x - ORIGIN[0]) * ROTATE[1, 0] + (y - ORIGIN[1]) * ROTATE[1, 1]
    )


def features(name):
    return json.loads((ROOT / "data" / f"{name}.geojson").read_text())["features"]


def polygon_parts(geometry):
    if geometry.is_empty:
        return
    if geometry.geom_type == "Polygon":
        yield geometry
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from polygon_parts(part)


def basemap(pbf, ax):
    crop = box(*CROP)
    buildings = []
    roads = []
    river = None
    river_id = 5347205
    processor = (osmium.FileProcessor(pbf)
                 .with_areas(osmium.filter.IdFilter([river_id]))
                 .with_filter(osmium.filter.EntityFilter(osmium.osm.WAY | osmium.osm.AREA))
                 .with_filter(osmium.filter.KeyFilter("building", "highway", "water", "natural")))
    for way in processor:
        if way.is_area():
            if not way.from_way() and way.orig_id() == river_id:
                geometry = from_wkb(bytes.fromhex(osmium.geom.WKBFactory().create_multipolygon(way)))
                river = transform(coords, make_valid(geometry)).intersection(crop)
            continue
        building = bool(way.tags.get("building")) and way.tags["building"] != "no"
        road = way.tags.get("highway")
        if not building and not road:
            continue
        geographic = [(n.lon, n.lat) for n in way.nodes if n.location.valid()]
        if len(geographic) < 2 or not any(
            90.366 < lon < 90.442 and 23.683 < lat < 23.746 for lon, lat in geographic
        ):
            continue
        points = [coords(lon, lat) for lon, lat in geographic]
        if building and len(points) >= 4 and points[0] == points[-1]:
            polygon = Polygon(points)
            if not polygon.is_valid:
                polygon = make_valid(polygon)
            buildings.extend(polygon_parts(polygon.intersection(crop)))
        if road and road not in {"proposed", "construction", "steps", "raceway", "platform"}:
            width = {
                "primary": 8, "secondary": 6, "tertiary": 5,
                "residential": 3.4, "living_street": 2.8, "service": 2.5,
            }.get(road, 1.5)
            line = LineString(points)
            if line.intersects(crop):
                roads.extend(polygon_parts(line.buffer(width, quad_segs=2).intersection(crop)))

    water = []
    for feature in features("context"):
        if feature["properties"]["osm_id"] == river_id or "Polygon" not in feature["geometry"]["type"]:
            continue
        polygon = transform(coords, shape(feature["geometry"])).intersection(crop)
        water.extend(polygon_parts(polygon))
    assert buildings and roads and river is not None and not river.is_empty

    # Already projected and rotated. Passing an unlabelled CRS keeps PrettyMaps
    # from reprojecting local Cartesian metre coordinates.
    southwest = Point(CROP[0] + 1, CROP[1] + 1)
    far_bank = next(part for part in polygon_parts(crop.difference(river))
                    if part.covers(southwest))
    west_land = prep(far_bank)
    far_buildings, near_buildings = [], []
    for footprint in buildings:
        bank = far_buildings if west_land.covers(footprint.representative_point()) else near_buildings
        bank.append(footprint)
    layers = (
        ("near-bank buildings", [MultiPolygon(near_buildings)], BUILDING, 0.61),
        ("far-bank buildings", [MultiPolygon(far_buildings)], BUILDING, 0.35),
        ("river", [river], RIVER, 1),
        ("ponds", [MultiPolygon(water)], RIVER, 0.48),
        ("lanes", [unary_union(roads)], PAPER, 1),
    )
    for zorder, (name, geometries, color, alpha) in enumerate(layers, start=1):
        frame = gpd.GeoDataFrame(geometry=geometries)
        plot_gdf(name, frame, ax, fc=color, ec="none", lw=0, alpha=alpha, zorder=zorder)
    print(f"Basemap: {len(buildings):,} building polygons and {len(roads):,} street shapes")
    return river


def icon(ax, path, xy, radius):
    fill, stroke = RED, PAPER
    ax.add_patch(Circle(xy, radius, facecolor=fill, edgecolor=PAPER,
                        linewidth=1.1, zorder=12))
    transform_icon = (Affine2D().translate(-12, -12).scale(radius / 14, -radius / 14)
                      .translate(*xy) + ax.transData)
    ax.add_patch(PathPatch(path, transform=transform_icon, facecolor="none",
                           edgecolor=stroke, linewidth=1.15,
                           capstyle="round", joinstyle="round", zorder=13))


class Bangla:
    """Shape the vendored Bengali font and draw the resulting glyph outlines."""

    def __init__(self):
        filename = ROOT / "vendor/noto-bengali.ttf"
        self.font = hb.Font(hb.Face(filename.read_bytes()))
        outline_font = TTFont(filename)
        self.glyphs = outline_font.getGlyphSet()
        self.names = outline_font.getGlyphOrder()

    def draw(self, ax, text, xy, size, color, center=False):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.font, buf)
        advance = sum(pos.x_advance for pos in buf.glyph_positions)
        scale = size / self.font.face.upem
        x, y = xy
        cursor = -advance / 2 if center else 0
        for glyph, pos in zip(buf.glyph_infos, buf.glyph_positions):
            assert glyph.codepoint, f"Missing Bengali glyph in {text}"
            pen = SVGPathPen(self.glyphs)
            self.glyphs[self.names[glyph.codepoint]].draw(pen)
            if pen.getCommands():
                placement = (Affine2D().translate(cursor + pos.x_offset, pos.y_offset)
                             .scale(scale).translate(x, y) + ax.transData)
                ax.add_patch(PathPatch(parse_path(pen.getCommands()), transform=placement,
                                       color=color, linewidth=0, zorder=15))
            cursor += pos.x_advance


def draw_stops(ax, paths):
    stops = features("restaurants")
    assert len(stops) == len({stop["id"] for stop in stops}) == 22
    labels = []
    badges = []
    halo = [effects.withStroke(linewidth=2.5, foreground=PAPER)]
    for stop in stops:
        p = stop["properties"]
        key = stop["id"]
        anchor = np.array(coords(*stop["geometry"]["coordinates"]))
        assert box(*CROP).contains(Point(anchor)), key
        marker = anchor + ICON_OFFSETS.get(key, (0, 0))
        radius = 30
        badges.append((key, marker, radius))
        if key in ICON_OFFSETS:
            ax.plot(*np.array([anchor, marker]).T, color=INK, lw=0.65, zorder=10)
            ax.scatter(*anchor, s=12, c=RED, edgecolor=PAPER, linewidth=0.5, zorder=11)
        icon(ax, paths[p["category_ids"][0]], marker, radius)
        dx, dy = LABEL_OFFSETS[key]
        x, y = marker + (dx, dy)
        ha = "left" if dx > 0 else "right"
        if abs(dx) > radius + 23 or abs(dy) > 20:
            start = marker + np.array([dx, dy]) / np.hypot(dx, dy) * radius
            end = (x - np.sign(dx) * 9, y)
            ax.plot(*np.array([start, end]).T, color=INK, lw=0.5, alpha=0.7, zorder=10)
        labels.append((key, ax.text(
            x, y, p["name"], ha=ha, va="center", size=18,
            color=INK, family="STIXGeneral",
            weight="bold", path_effects=halo, zorder=14,
        )))
    return labels, badges


def label_river(ax, river, bangla):
    # Find a wide enough reach inside the map for a horizontal name.
    bounds = box(CROP[0] + 140, -810, -590, 100)
    region = river.intersection(bounds)
    choices = [(x, y) for x in range(-1750, -600, 10) for y in range(-1050, 1050, 10)
               if region.contains(Point(x, y))]
    x, y = max(choices, key=lambda xy: river.boundary.distance(Point(xy)))
    ax.text(x, y + 14, "BURIGANGA", ha="center", va="center", size=8.2,
            weight="bold", color=PAPER, zorder=8)
    bangla.draw(ax, "বুড়িগঙ্গা", (x, y - 40), 45, PAPER, center=True)


def draw_page(ax, bangla):
    ax.add_patch(Rectangle((33, 33), 2334, 2934, fill=False, edgecolor=RED, lw=1.5))
    ax.add_patch(Rectangle((45, 45), 2310, 2910, fill=False, edgecolor=BUILDING, lw=0.6))
    ax.text(1200, 2820, "A Taste of Old Dhaka", size=53, weight="bold",
            fontfamily="STIXGeneral", color=INK, va="center", ha="center")
    bangla.draw(ax, "পুরান ঢাকার স্বাদ", (1200, 2692), 73, RED, center=True)
    ax.text(1200, 2626, "30DayMapChallenge 2026 · Day 23 · Taste", size=15,
            color=INK, va="center", ha="center")
    for x in (190, 2210):
        ax.scatter(x, 2760, marker="D", s=58, color=GOLD, edgecolor=RED, linewidth=1)
        ax.plot([x - 49, x + 49], [2738, 2738], color=RED, lw=0.8)
    ax.text(100, 69, "© OpenStreetMap contributors · openstreetmap.org/copyright",
            size=11.5, color=INK, va="center")


def render(pbf, output):
    js = (ROOT / "app.js").read_text()
    paths = {key: parse_path(value) for key, value in re.findall(
        r"(\w+):'([^']+)'", re.search(r"const paths=(.*?);", js)[1]
    )}
    bangla = Bangla()
    fig = plt.figure(figsize=(12, 15), dpi=200, facecolor=PAPER)
    page = fig.add_axes([0, 0, 1, 1], xlim=(0, 2400), ylim=(0, 3000))
    page.set_axis_off()
    draw_page(page, bangla)
    ax = fig.add_axes([100 / 2400, 95 / 3000, MAP_WIDTH / 2400, MAP_HEIGHT / 3000],
                      facecolor=LAND, aspect="equal")
    ax.set(xlim=(CROP[0], CROP[2]), ylim=(CROP[1], CROP[3]), xticks=[], yticks=[])
    for spine in ax.spines.values():
        spine.set(color=RED, linewidth=0.7, zorder=20)
    river = basemap(pbf, ax)
    label_river(ax, river, bangla)

    # Project two points on the same meridian to obtain true north on this map.
    tail = np.array([CROP[2] - 340, 2120])
    north = np.subtract(coords(90.407, 23.715), coords(90.407, 23.714))
    head = tail + 140 * north / np.linalg.norm(north)
    ax.annotate("", xy=head, xytext=tail, arrowprops={
        "arrowstyle": "-|>", "color": INK, "lw": 1.5, "mutation_scale": 14,
    }, zorder=9)
    ax.text(head[0] + 26, head[1] + 18, "N", size=10, color=INK,
            weight="bold", ha="center", va="center", zorder=9)
    lalbagh = next(f for f in features("landmarks") if f["properties"]["name"] == "Lalbagh Fort")
    x, y = coords(*lalbagh["geometry"]["coordinates"])
    ax.text(x + 32, y - 30, "LALBAGH FORT", size=7.5, color=INK, weight="bold",
            va="center", path_effects=[effects.withStroke(linewidth=2.5, foreground=PAPER)],
            zorder=9)
    ax.scatter(x, y, marker="D", s=8, c=INK, zorder=9)
    labels, badges = draw_stops(ax, paths)

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    collisions = []
    for index, (key, label) in enumerate(labels):
        bounds = label.get_window_extent(renderer).padded(2)
        assert ax.bbox.contains(bounds.x0, bounds.y0) and ax.bbox.contains(bounds.x1, bounds.y1)
        for other_key, other in labels[index + 1:]:
            if bounds.overlaps(other.get_window_extent(renderer).padded(2)):
                collisions.append(f"Labels collide: {key}, {other_key}")
        for other_key, xy, radius in badges:
            center = ax.transData.transform(xy)
            edge = ax.transData.transform(xy + [radius, 0])
            nearest = np.clip(center, [bounds.x0, bounds.y0], [bounds.x1, bounds.y1])
            if np.linalg.norm(center - nearest) < edge[0] - center[0]:
                collisions.append(f"Label {key} overlaps marker {other_key}")
    for index, (key, xy, radius) in enumerate(badges):
        if not box(*CROP).covers(Point(xy).buffer(radius)):
            collisions.append(f"Marker falls outside crop: {key}")
        for other_key, other_xy, other_radius in badges[index + 1:]:
            if np.linalg.norm(xy - other_xy) < radius + other_radius + 4:
                collisions.append(f"Markers collide: {key}, {other_key}")

    if collisions:
        raise ValueError("\n".join(collisions))
    fig.savefig(output, dpi=200, facecolor=PAPER)
    plt.close(fig)
    print(f"Wrote {output} (2400 × 3000)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pbf", type=Path, required=True, help="Geofabrik Bangladesh OSM PBF")
    parser.add_argument("--output", type=Path, default=ROOT / "poster.png")
    args = parser.parse_args()
    render(args.pbf, args.output)
