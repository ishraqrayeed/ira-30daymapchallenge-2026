"""Render the focused, top-down OpenWizardMap poster from local GeoJSON."""
import argparse
import json
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.patheffects as effects
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.font_manager import FontProperties
from matplotlib.offsetbox import AnnotationBbox, HPacker, TextArea
from shapely import box, contains_xy, union_all
from shapely.affinity import translate

from reconstruct import EXTENT, OUTPUT, ROOT

PAPER = "#f5f0e4"
INK = "#283d32"
QUIET = "#576b5e"
DARK_WOOD = "#31563f"
SHORE = "#487d86"
STONE_EDGE = "#70533e"
ROAD = "#fff8e9"
ROAD_EDGE = "#b8a995"
PATH = "#92765a"
PALETTES = {
    "atlas": ("#e8dfc9", "#426b50", "#b9cc91", "#a1b77d", "#78aeb5", "#c3a080", "#d9cbb0"),
    "architectural": ("#ebe0c9", "#55815e", "#c6ce91", "#a4b97d", "#85b4ba", "#d0a588", "#e0cdb1"),
    "osm": ("#f0ead9", "#8aab7e", "#c4d49d", "#aabd84", "#95c3cc", "#cbb8a8", "#dfd7c6"),
}
VENDOR = ROOT / "vendor"
REGULAR = FontProperties(fname=VENDOR / "noto.ttf")
ITALIC = FontProperties(fname=VENDOR / "noto-italic.ttf")


def read_layers():
    manifest = json.loads((OUTPUT / "manifest.json").read_text())
    layers = {}
    for name in manifest["layers"]:
        layer = gpd.read_file(OUTPUT / f"{name}.geojson").to_crs(3857)
        # Restore the local drawing units used in the digitizing sketch.
        layer.geometry = (layer.geometry.scale(1 / 24, -1 / 24, origin=(0, 0))
                          .translate(682, 841.5))
        layers[name] = layer
    return layers


def texture(ax, geometries, *, tree=False):
    """Place decorative marks strictly within the land cover mask."""
    area = union_all(geometries).buffer(-1.05)
    minx, miny, maxx, maxy = area.bounds
    rng = np.random.default_rng(2505 if tree else 2506)
    spacing = 2.6 if tree else 2.1
    x, y = np.meshgrid(np.arange(minx, maxx, spacing), np.arange(miny, maxy, spacing))
    x, y = x.ravel(), y.ravel()
    x += rng.uniform(-spacing * .48, spacing * .48, len(x))
    y += rng.uniform(-spacing * .48, spacing * .48, len(y))
    keep = contains_xy(area, x, y)
    x, y = x[keep], y[keep]
    dots = rng.uniform(.10, .56, len(x))
    ax.scatter(x, y, s=dots, color="#273e2e" if tree else "#718058",
               alpha=.34 if tree else .22, linewidths=0, zorder=3)
    if tree:
        selected = rng.random(len(x)) > .42
        centers = np.column_stack((x[selected], y[selected]))
        scale = rng.uniform(.54, 1.40, len(centers))
        colors = np.tile([.09, .23, .15, 1], (len(centers), 1))
        colors[:, 3] = rng.uniform(.23, .76, len(centers))
        marks = ([[-.64, .38], [0, -.66], [.64, .38]], [[0, -.15], [0, .69]])
        for mark in marks:
            segments = centers[:, None, :] + scale[:, None, None] * np.asarray(mark)
            ax.add_collection(LineCollection(segments, colors=colors, linewidths=.36, zorder=3))
        spacing = rng.uniform(.18, .55, len(centers))
        hatch = np.stack((centers + [1.1, -.3], centers + np.c_[1.1 + spacing, .20 + spacing]), axis=1)
        ax.add_collection(LineCollection(hatch, colors="#bad2af", linewidths=.27,
                                         alpha=.16, zorder=3))


def grain(ax, extent, *, seed, opacity, zorder):
    rng = np.random.default_rng(seed)
    mask = rng.beta(2, 6, (560, 560))
    image = np.empty((*mask.shape, 4))
    image[..., :3] = [.26, .30, .21]
    image[..., 3] = mask * opacity
    ax.imshow(image, extent=extent, interpolation="nearest", aspect="auto", zorder=zorder)


def paint_map(ax, layers, palette):
    _, wood, grass, garden, water, stone, courtyard = palette
    def area(name, fill, edge="none", width=.45, zorder=2):
        layers[name].plot(ax=ax, facecolor=fill, edgecolor=edge, linewidth=width, zorder=zorder)

    def line(name, color, width, zorder, style="-"):
        layers[name].plot(ax=ax, color=color, linewidth=width, zorder=zorder,
                          linestyle=style, capstyle="round", joinstyle="round")

    area("grassland", grass, "#a1b587")
    texture(ax, layers["grassland"].geometry)
    area("woodland", wood, DARK_WOOD, .65)
    woodland_core = layers["woodland"].geometry.buffer(-3)
    woodland_core[~woodland_core.is_empty].plot(ax=ax, color="#203e2d", alpha=.16, zorder=2.1)
    texture(ax, layers["woodland"].geometry, tree=True)
    area("gardens", garden, "#7d9a6d", .60, 4)
    area("sports", "#96b887", "#54795b", .75, 4)
    inner = layers["sports"][layers["sports"].name == ""]
    inner.plot(ax=ax, facecolor="#afc895", edgecolor="#e3e8bf", linewidth=.8, zorder=5)
    # Thin inner stroke gives the track and the shoreline a readable edge at print size.
    gpd.GeoSeries(inner.geometry.buffer(-1.4).boundary).plot(
        ax=ax, color="#6e976a", linewidth=.4, zorder=5,
    )
    area("water", water, SHORE, .64, 6)
    printable = box(*EXTENT).buffer(-1.8)
    shore = layers["water"].geometry.buffer(-1.25).boundary.intersection(printable)
    shore[~shore.is_empty].plot(ax=ax, color="#b9d7d3", alpha=.72, linewidth=.44, zorder=7)
    line("waterways", "#719da1", 1.65, 7)
    line("waterways", water, 1.17, 8)
    area("courtyards", courtyard, "#a7977b", .58, 9)
    line("roads", ROAD_EDGE, 2.65, 10)
    line("roads", ROAD, 1.65, 11)
    line("footpaths", "#f0e6d1", 1.42, 12)
    line("footpaths", PATH, .78, 13, (0, (1.85, 2.1)))
    line("bridges", STONE_EDGE, 2.9, 14)
    line("bridges", "#e9d9bb", 1.72, 15)
    line("walls", "#846b53", 1.6, 14)
    line("walls", "#cfb592", .60, 15)
    roofs = layers["buildings"]
    shadow = union_all([translate(geometry, xoff=.65, yoff=1.00) for geometry in roofs.geometry])
    gpd.GeoSeries([shadow]).plot(ax=ax, color="#61594b", alpha=.22, zorder=16)
    towers = roofs.name.str.contains("Tower|Owlery", case=False)
    roofs[~towers].plot(ax=ax, facecolor=stone, edgecolor=STONE_EDGE, linewidth=.70, zorder=17)
    roofs[towers].plot(ax=ax, facecolor="#b78f72", edgecolor=STONE_EDGE, linewidth=.70, zorder=18)
    area("greenhouses", "#91ad91", "#4e715a", .72, 18)
    line("building_lines", "#70533e", .43, 19)


def add_labels(ax):
    def label(name, x, y, size, color=INK, *, font=REGULAR, halo=None, width=1.05,
              rotation=0, weight="normal"):
        outline = [effects.withStroke(linewidth=width, foreground=halo, alpha=.80)] if halo else []
        kwargs = {"fontproperties": font} if font else {"fontfamily": "DejaVu Sans", "fontweight": weight}
        ax.text(x, y, name, fontsize=size, color=color, ha="center", va="center",
                linespacing=1.05, rotation=rotation, zorder=30, path_effects=outline, **kwargs)

    def detail(name, x, y, anchor=None):
        if anchor:
            anchor_x, anchor_y = anchor
            # Start the pen outside the label instead of underlining it.
            dx = anchor_x - x
            start_x = x + np.sign(dx) * min(abs(dx) * .65, len(name) * .91)
            ax.plot([start_x, anchor_x], [y, anchor_y], color="#695745", linewidth=.36, zorder=27)
        label(name, x, y, 9.0, "#4a392c", halo="#efe5cf", width=.8)

    label("Hogwarts Castle", 651, 877, 18.2, font=None, weight="semibold", halo="#e8dfc9", width=1.35)
    label("F O R B I D D E N  F O R E S T", 617, 790, 10.4, "#244431", halo="#e8dfc9", width=.9)
    label("Black Lake", 784, 991, 20, "#234e57", font=ITALIC, rotation=77)
    label("Quidditch\nPitch", 549, 937, 10.4, "#2e4932", halo="#bfd39c", width=.84)
    detail("Greenhouses", 713, 871)
    detail("Astronomy Tower", 610, 946, (640, 943))
    detail("Central Hall", 683, 935)
    detail("Great Hall", 737, 1005)
    detail("Boathouse", 779, 889)
    detail("Clock Tower", 644, 1003, (671, 1001))
    detail("Viaduct Courtyard", 738, 945)
    detail("Owlery", 586, 1022)
    detail("Groundskeeper’s Hut", 692, 1056, (664, 1054))
    label("Flying Class Lawn", 600, 892, 7.7, "#35533c", halo="#e8dfc9", width=.8)
    ax.scatter([664], [1054], s=6, facecolor="#b38c6c", edgecolor=STONE_EDGE,
               marker="s", linewidth=.5, zorder=28)


def header(fig):
    fig.text(.5, .978, "3 0   D A Y   M A P   C H A L L E N G E   ·   D A Y   2 5   ·   I S   T H I S   A   M A P ?",
             ha="center", va="center", fontproperties=REGULAR, fontsize=7.7, color=QUIET)
    brand = [TextArea(word, textprops={"fontfamily": "DejaVu Sans", "fontweight": "bold",
                                      "fontsize": 31.5, "color": color})
             for word, color in (("Open", INK), ("Wizard", DARK_WOOD), ("Map", INK))]
    title = AnnotationBbox(HPacker(children=brand, align="baseline", pad=0, sep=0),
                           (.5, .949), xycoords=fig.transFigure, frameon=False, pad=0)
    fig.add_artist(title)
    fig.text(.5, .917, "Hogwarts, mapped as if it were real.", ha="center", va="center",
             fontproperties=REGULAR, fontsize=10.5, color=QUIET)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--candidates", metavar="DIR", type=Path, help="write three review PNGs")
    modes.add_argument("--final", choices=PALETTES, help="write deliverables using the selected palette")
    args = parser.parse_args()
    plt.rcParams["pdf.fonttype"] = 42
    layers = read_layers()
    if args.candidates:
        args.candidates.mkdir(parents=True, exist_ok=True)
        for name, palette in PALETTES.items():
            fig = render(layers, palette)
            fig.savefig(args.candidates / f"{name}.png", dpi=115)
            plt.close(fig)
    else:
        fig = render(layers, PALETTES[args.final])
        destination = ROOT / "output"
        destination.mkdir(exist_ok=True)
        fig.savefig(destination / "openwizardmap.png", dpi=420)
        fig.savefig(destination / "openwizardmap-linkedin.png", dpi=200)
        fig.savefig(destination / "openwizardmap.pdf", metadata={
            "Title": "OpenWizardMap", "Subject": "Day 25 of the 30 Day Map Challenge",
        })
        plt.close(fig)


def render(layers, palette):
    fig = plt.figure(figsize=(10.5, 11.75), facecolor=PAPER)
    paper = fig.add_axes([0, 0, 1, 1], zorder=-1, frameon=False)
    paper.set_axis_off()
    grain(paper, (0, 1, 0, 1), seed=2507, opacity=.05, zorder=0)
    ax = fig.add_axes([.014, .026, .972, .869], facecolor=palette[0])
    left, top, right, bottom = EXTENT
    grain(ax, (left, right, bottom, top), seed=2508, opacity=.075, zorder=.7)
    paint_map(ax, layers, palette)
    add_labels(ax)
    ax.set(xlim=(left, right), ylim=(bottom, top), aspect="equal", xticks=[], yticks=[])
    for spine in ax.spines.values():
        spine.set_color("#78816c")
        spine.set_linewidth(.68)
        spine.set_zorder(40)
    header(fig)
    fig.text(.5, .012, "Fictional geography reconstructed from Hogwarts Legacy · Cartography inspired by OpenStreetMap and PrettyMaps",
             ha="center", va="center", fontproperties=REGULAR, fontsize=7.5, color=QUIET)
    return fig


if __name__ == "__main__":
    main()
