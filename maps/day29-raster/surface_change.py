"""Render the Lahaina portrait with a continuous dNBR map and matched imagery."""

from before_after import VISIBLE, visible_luminance
import build

import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, PowerNorm
from matplotlib.patches import Rectangle
import numpy as np
from rasterio.features import geometry_mask
from rasterio.transform import from_origin
from rasterio.warp import transform
from shapely.geometry import LineString, Point

COMPARISON = (739920, 2309040, 743320, 2310380)
MAP_WEST = 734720
DISPLAY_CAP = 0.60
STRONG = 0.30


def check_pattern(values, valid_land, grid, land, harbor):
    rows, cols = np.where(valid_land & (values >= STRONG))
    x, y = grid * (cols + .5, rows + .5)
    # The vector import is clipped to the inset bounds. Exclude the resulting
    # artificial straight edges from the distance-to-shore diagnostic.
    west, south, east, north = build.MAP_BOUNDS
    boundaries = land.boundary.difference(
        LineString([(west, south), (east, south), (east, north),
                    (west, north), (west, south)]).buffer(.01)
    )
    coastal = sum(boundaries.distance(Point(px, py)) <= 1000 for px, py in zip(x, y))
    near_harbor = np.count_nonzero(np.hypot(x - harbor[0], y - harbor[1]) <= 1000)
    print(f"Valid land: {valid_land.sum():,}. At or above {STRONG:.2f}: {len(rows):,}. "
          f"Within 1 km of the coast: {coastal:,}; within 1 km of the harbor: {near_harbor:,}.")
    print(f"Strong cells at least 1 km north/south of harbor: "
          f"{np.count_nonzero(y >= harbor[1] + 1000):,} / "
          f"{np.count_nonzero(y <= harbor[1] - 1000):,}.")
    return coastal, near_harbor, len(rows)


def main():
    build.CACHE.mkdir(parents=True, exist_ok=True)
    build.OUTPUT.mkdir(parents=True, exist_ok=True)
    land = build.load_shoreline()
    values, grid, _ = build.load_map_values()
    west, south, east, north = build.MAP_BOUNDS
    harbor_x, harbor_y = transform("EPSG:4326", build.CRS, [build.HARBOR[0]], [build.HARBOR[1]])
    harbor = (harbor_x[0], harbor_y[0])
    is_land = geometry_mask([land], values.shape, grid, invert=True)
    valid_land = is_land & np.isfinite(values)
    coastal, near_harbor, strong = check_pattern(values, valid_land, grid, land, harbor)

    scenes = [build.load_scene(day, COMPARISON, VISIBLE) for day in build.DAYS]
    lights = [visible_luminance(scene) for scene in scenes]
    cw, cs, ce, cn = COMPARISON
    pixels = from_origin(cw, cn, 10, 10)
    land_10m = geometry_mask([land], lights[0].shape, pixels, invert=True)
    pooled = np.concatenate([light[land_10m & np.isfinite(light)] for light in lights])
    low, high = np.percentile(pooled, (2, 98))
    print(f"Comparison pooled land stretch: {low:.5f}–{high:.5f}")

    figure = plt.figure(figsize=(8, 10), dpi=300, facecolor="white")
    left, width, gap = .072, .856, .022
    figure.text(left - .006, .924, "Lahaina", family="DejaVu Serif", fontsize=50)
    figure.text(left, .887, "Satellite-observed surface change after the August 2023 wildfire",
                fontsize=11)

    panel_width = (width - gap) / 2
    panel_height = .8 * panel_width * (cn - cs) / (ce - cw)
    panel_bottom = .710
    for index, (label, light) in enumerate(zip(("Aug 3 · Before", "Aug 13 · After"), lights)):
        panel_left = left + index * (panel_width + gap)
        figure.text(panel_left, panel_bottom + panel_height + .012, label,
                    fontsize=11, weight="medium")
        panel = figure.add_axes((panel_left, panel_bottom, panel_width, panel_height))
        gray = .13 + .75 * np.clip((light - low) / (high - low), 0, 1)
        panel.imshow(np.where(np.isfinite(gray), gray, .94), cmap="gray",
                     vmin=0, vmax=1, interpolation="nearest", extent=(cw, ce, cs, cn))
        panel.set_axis_off()

    map_bottom = .097
    map_height = .8 * width * (north - south) / (east - MAP_WEST)
    figure.text(left, map_bottom + map_height + .018, "Where the surface changed",
                family="DejaVu Serif", fontsize=17)
    ax = figure.add_axes((left, map_bottom, width, map_height), facecolor=".90")
    ax.set(xlim=(MAP_WEST, east), ylim=(south, north), aspect="equal", xticks=[], yticks=[])
    ax.spines[:].set_visible(False)
    shore = ax.add_patch(build.land_patch(land))
    shore.set_facecolor(".966")
    shore.set_edgecolor(".63")
    shore.set_linewidth(.43)

    ramp = LinearSegmentedColormap.from_list(
        "surface change", [(0, "#F6E5E3"), (.56, "#C65A50"), (1, "#762A27")], N=1024)
    norm = PowerNorm(1.32, vmin=0, vmax=DISPLAY_CAP, clip=True)
    ax.imshow(np.ma.masked_where(~valid_land | (values <= 0), values),
              extent=(west, east, south, north), interpolation="nearest",
              cmap=ramp, norm=norm, zorder=2)
    rows, cols = np.where(is_land & ~np.isfinite(values))
    dots = ax.scatter(west + 20 * (cols + .5), north - 20 * (rows + .5),
                      s=.20, color=".54", linewidths=0, zorder=3)
    dots.set_clip_path(shore)

    ax.add_patch(Rectangle((cw, cs), ce - cw, cn - cs, fill=False, edgecolor=".40",
                           linestyle=(0, (3, 2)), lw=.55, zorder=4))
    ax.text(cw - 100, cn, "Comparison crop", va="center", ha="right",
            color=".29", fontsize=8.5, zorder=5)
    ax.annotate("Lahaina Harbor", xy=harbor, xytext=(-61, -19), textcoords="offset points",
                ha="right", va="center", color=".12", fontsize=10, zorder=5,
                arrowprops={"arrowstyle": "-", "color": ".25", "lw": .6,
                            "shrinkA": 3, "shrinkB": 1})
    if coastal > strong / 2 and near_harbor:
        ax.text(.049, .93, "Strong changes clustered\naround Lahaina Harbor\nand along the coast.",
                transform=ax.transAxes, fontsize=12, color=".16", va="top", linespacing=1.4)

    figure.text(left, .074, "Satellite-observed change (dNBR), Aug 3–13, 2023", fontsize=9.4)
    cax = figure.add_axes((left, .057, .33, .009))
    legend = figure.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=ramp),
                             cax=cax, orientation="horizontal")
    legend.outline.set_visible(False)
    legend.set_ticks([0, .20, .40, DISPLAY_CAP], labels=["0", "0.20", "0.40", "≥0.60"])
    legend.ax.tick_params(labelsize=8.5, length=2, width=.55, pad=2)
    key = Rectangle((.718, .056), .022, .012, transform=figure.transFigure, facecolor=".966",
                    edgecolor=".54", hatch="...", linewidth=.35)
    figure.add_artist(key)
    figure.text(.75, .057, "Masked land", fontsize=9)
    figure.text(left, .025, "Contains modified Copernicus Sentinel-2 data 2023", fontsize=8)
    figure.savefig(build.OUTPUT / "lahaina-surface-change.png", dpi=300)
    plt.close(figure)


if __name__ == "__main__":
    main()
