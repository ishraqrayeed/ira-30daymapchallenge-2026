"""Render the aligned natural-color and dNBR views for the Lahaina triptych."""

from before_after import VISIBLE, visible_luminance
import build
from surface_change import DISPLAY_CAP

import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, PowerNorm
from matplotlib.patches import Rectangle
import numpy as np
from rasterio.features import geometry_mask
from rasterio.transform import from_origin
from rasterio.warp import transform
from rasterio.windows import from_bounds
from shapely.geometry import box

BOUNDS = (739500, 2305760, 744900, 2314060)
HEADINGS = ("Aug 3 · Before", "Aug 13 · After", "Change detected with infrared")


def natural_color(land):
    west, _, _, north = BOUNDS
    scenes = [build.load_scene(day, BOUNDS, VISIBLE) for day in build.DAYS]
    luminances = [visible_luminance(scene) for scene in scenes]
    on_land = geometry_mask([land], luminances[0].shape, from_origin(west, north, 10, 10),
                            invert=True)
    pooled = np.concatenate([light[on_land & np.isfinite(light)] for light in luminances])
    low, high = np.percentile(pooled, [1, 99])
    print(f"Shared RGB stretch from pooled land luminance: {low:.5f}–{high:.5f}")
    imagery = []
    for scene, light in zip(scenes, luminances):
        rgb = np.stack([scene[band] for band in ("red", "green", "blue")], axis=-1)
        rgb = np.clip((rgb - low) / (high - low), 0, 1) ** (1 / 1.65)
        masked = ~np.isfinite(light)
        rgb[masked] = .89
        print(f"Masked image pixels: {np.count_nonzero(masked):,}")
        imagery.append(rgb)
    return imagery


def main():
    build.CACHE.mkdir(parents=True, exist_ok=True)
    build.OUTPUT.mkdir(parents=True, exist_ok=True)
    west, south, east, north = BOUNDS
    extent = (west, east, south, north)
    land = build.load_shoreline().intersection(box(*BOUNDS))
    imagery = natural_color(land)

    full_values, full_grid, _ = build.load_map_values()
    window = from_bounds(*BOUNDS, full_grid)
    values = full_values[window.toslices()]
    grid = from_origin(west, north, 20, 20)
    on_land = geometry_mask([land], values.shape, grid, invert=True)
    change = np.ma.masked_where(~on_land | ~np.isfinite(values) | (values <= 0), values)
    print(f"Positive land cells: {change.count():,}; at display cap: "
          f"{np.count_nonzero(change.filled(0) >= DISPLAY_CAP):,}")

    figure = plt.figure(figsize=(12, 8), dpi=250, facecolor="white")
    left, width, gutter, bottom = .043, .296, .012, .139
    height = 1.5 * width * (north - south) / (east - west)
    figure.text(left - .0035, .924, "Lahaina", family="DejaVu Serif", fontsize=45)
    figure.text(left, .878, "What infrared reveals about the August 2023 wildfire", fontsize=13.8)

    x, y = transform("EPSG:4326", build.CRS, [build.HARBOR[0]], [build.HARBOR[1]])
    harbor = (x[0], y[0])
    axes = []
    for index, heading in enumerate(HEADINGS):
        panel_left = left + index * (width + gutter)
        figure.text(panel_left, bottom + height + .012, heading, fontsize=13.4, weight="medium")
        ax = figure.add_axes((panel_left, bottom, width, height), facecolor=".895")
        ax.set(xlim=(west, east), ylim=(south, north), aspect="equal", xticks=[], yticks=[])
        ax.spines[:].set_visible(False)
        axes.append(ax)
    for ax, rgb in zip(axes[:2], imagery):
        ax.imshow(rgb, extent=extent, interpolation="nearest")

    ax = axes[2]
    shoreline = ax.add_patch(build.land_patch(land))
    shoreline.set_facecolor(".963")
    shoreline.set_edgecolor(".64")
    shoreline.set_linewidth(.45)
    ramp = LinearSegmentedColormap.from_list(
        "surface change", [(0, "#F6E5E3"), (.56, "#C65A50"), (1, "#762A27")], N=1024)
    norm = PowerNorm(1.32, vmin=0, vmax=DISPLAY_CAP, clip=True)
    ax.imshow(change, extent=extent, interpolation="nearest", cmap=ramp, norm=norm, zorder=2)
    rows, cols = np.where(on_land & ~np.isfinite(values))
    dots = ax.scatter(west + 20 * (cols + .5), north - 20 * (rows + .5), s=.26,
                      color=".53", linewidths=0, zorder=3)
    dots.set_clip_path(shoreline)

    for ax in axes:
        ax.plot(*harbor, marker="o", markersize=7, markeredgewidth=1.5,
                markerfacecolor="#202020", markeredgecolor="white", zorder=6)
    axes[2].annotate("Lahaina Harbor", xy=harbor, xytext=(-13, -19), textcoords="offset points",
                     ha="right", va="center", color=".1", fontsize=9.4, zorder=5,
                     arrowprops={"arrowstyle": "-", "color": ".22", "lw": .65,
                                 "shrinkB": 3, "shrinkA": 3})

    change_left = left + 2 * (width + gutter)
    figure.text(change_left, .111, "Positive dNBR · Aug 3–13, 2023", fontsize=10.5)
    cax = figure.add_axes((change_left, .091, .183, .011))
    legend = figure.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=ramp), cax=cax,
                             orientation="horizontal")
    legend.outline.set_visible(False)
    legend.set_ticks([0, .20, .40, DISPLAY_CAP], labels=["0", "0.20", "0.40", "≥0.60"])
    legend.ax.tick_params(labelsize=8.5, length=2, width=.5, pad=2)
    key = Rectangle((change_left + .204, .089), .012, .014,
                    transform=figure.transFigure, facecolor=".963",
                    edgecolor=".53", hatch="...", linewidth=.4)
    figure.add_artist(key)
    figure.text(change_left + .222, .090, "Masked land", fontsize=8.8)
    figure.text(left, .083, "Sentinel-2 · 20 m analysis grid · dNBR = NBR before − NBR after",
                fontsize=10)
    figure.text(left, .048, "Contains modified Copernicus Sentinel-2 data 2023", fontsize=8.8)
    figure.savefig(build.OUTPUT / "lahaina-triptych.png", dpi=250)
    plt.close(figure)


if __name__ == "__main__":
    main()
