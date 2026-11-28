"""Render matching visible-light Sentinel-2 views of Lahaina."""

import argparse

import build

import matplotlib.pyplot as plt
from matplotlib.colors import to_rgb
from matplotlib.patches import Rectangle
import numpy as np
from rasterio.features import geometry_mask
from rasterio.transform import from_origin
from rasterio.warp import transform
from shapely.geometry import box

VISIBLE = {"red": 10, "green": 10, "blue": 10, "scl": 20}
LUMINANCE = (0.2126, 0.7152, 0.0722)
DATES = ("August 3, 2023 · Before the fire", "August 13, 2023 · After the fire")
MASK_GRAY = 0.92
ACCENTS = {
    "amber": ("#E5A84B", 0.58, "Strong satellite-observed change (dNBR)"),
    "brick-red": ("#C65A50", 0.65, "Strong satellite-observed change, Aug 3–13 (dNBR)"),
}
CHANGE_THRESHOLD = 0.30


def visible_luminance(scene):
    rgb = np.stack([scene[band] for band in ("red", "green", "blue")], axis=-1)
    lightness = rgb @ np.array(LUMINANCE, dtype="float32")
    scl = scene["scl"]
    bad_scl = np.isin(scl, (0, 1, 3, 8, 9, 10, 11))
    bad_pixels = bad_scl.repeat(2, axis=0).repeat(2, axis=1)
    return np.where(bad_pixels, np.nan, lightness)


def change_overlay(shoreline, lights, color, opacity):
    values, grid, _ = build.load_map_values()
    # Exclude the entire native cell if it touches mapped water or either
    # visible scene has a masked 10 m subpixel.
    water = box(*build.MAP_BOUNDS).difference(shoreline)
    touches_water = geometry_mask([water], values.shape, grid, all_touched=True, invert=True)
    masked = build.any_subpixel(~np.isfinite(lights[0]) | ~np.isfinite(lights[1]))
    highlight = (values > CHANGE_THRESHOLD) & ~touches_water & ~masked
    print(f"Highlighted cells: {np.count_nonzero(highlight):,}. "
          f"Above-threshold cells screened at shoreline: "
          f"{np.count_nonzero((values > CHANGE_THRESHOLD) & touches_water)}.")
    rgba = np.empty((*values.shape, 4), dtype="float32")
    rgba[..., :3] = to_rgb(color)
    rgba[..., 3] = np.where(highlight, opacity, 0)
    return rgba


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    variants = parser.add_mutually_exclusive_group()
    for name in ACCENTS:
        variants.add_argument(f"--{name}", dest="accent", action="store_const", const=name)
    args = parser.parse_args()
    build.CACHE.mkdir(parents=True, exist_ok=True)
    build.OUTPUT.mkdir(parents=True, exist_ok=True)
    west, south, east, north = build.MAP_BOUNDS
    grid = from_origin(west, north, 10, 10)
    extent = (west, east, south, north)
    scenes = [build.load_scene(day, build.MAP_BOUNDS, VISIBLE) for day in build.DAYS]
    lights = [visible_luminance(scene) for scene in scenes]
    shoreline = build.load_shoreline()
    land = geometry_mask([shoreline], lights[0].shape, grid, invert=True)
    accent = ACCENTS.get(args.accent)
    overlay = change_overlay(shoreline, lights, *accent[:2]) if accent else None
    valid_land = [light[land & np.isfinite(light)] for light in lights]
    low, high = np.percentile(np.concatenate(valid_land), (2, 98))
    print(f"Pooled land stretch: {low:.5f}–{high:.5f}")

    figure = plt.figure(figsize=(12, 8), dpi=250, facecolor="white")
    left, gutter, width, bottom = 0.053, 0.016, 0.439, 0.075
    height = 1.5 * width * (north - south) / (east - west)
    top = bottom + height
    figure.text(left - 0.004, 0.906, "Lahaina", family="DejaVu Serif", fontsize=47)
    figure.text(left, 0.856, "The August 2023 wildfire seen from Sentinel-2.", fontsize=12.5)

    x, y = transform("EPSG:4326", build.CRS, [build.HARBOR[0]], [build.HARBOR[1]])
    any_masked = False
    for index, (date, scene, light) in enumerate(zip(DATES, scenes, lights)):
        panel_left = left + index * (width + gutter)
        figure.text(panel_left, top + 0.015, date, fontsize=14, fontweight="medium")
        ax = figure.add_axes((panel_left, bottom, width, height))
        ax.set(xlim=(west, east), ylim=(south, north), aspect="equal")
        ax.set_axis_off()

        grayscale = 0.13 + 0.75 * np.clip((light - low) / (high - low), 0, 1)
        masked = ~np.isfinite(light)
        any_masked |= masked.any()
        rows, cols = np.indices(light.shape, sparse=True)
        stipple = np.where((rows % 4 == 0) & (cols % 4 == 0), 0.36, MASK_GRAY)
        grayscale[masked] = np.broadcast_to(stipple, light.shape)[masked]
        ax.imshow(grayscale, cmap="gray", vmin=0, vmax=1, extent=extent,
                  interpolation="nearest")

        if index == 1 and overlay is not None:
            ax.imshow(overlay, extent=extent, interpolation="nearest", zorder=2)

        ax.annotate("Lahaina Harbor", xy=(x[0], y[0]), xytext=(-13, 0),
                    textcoords="offset points", ha="right", va="center",
                    fontsize=11.5, color="white",
                    arrowprops={"arrowstyle": "-", "color": "white", "lw": 0.6,
                                "shrinkA": 4, "shrinkB": 2})

        scl = scene["scl"]
        print(date, f"masked pixels {masked.sum():,} ({masked[land].sum():,} on land)",
              "SCL cloud, shadow, NoData:",
              np.isin(scl, (8, 9, 10)).sum(), (scl == 3).sum(), (scl == 0).sum())

    figure.text(left, 0.039, "Contains modified Copernicus Sentinel-2 data 2023", fontsize=9)
    if any_masked:
        key = Rectangle((0.748, 0.036), 0.012, 0.016, transform=figure.transFigure,
                        facecolor=str(MASK_GRAY), edgecolor="0.48", linewidth=.35, hatch="...")
        figure.add_artist(key)
        figure.text(0.766, 0.039, "Masked imagery", fontsize=9)
    if accent:
        color, opacity, label = accent
        key = Rectangle((0.433, 0.036), 0.012, 0.016, transform=figure.transFigure,
                        facecolor=color, edgecolor="none", alpha=opacity)
        figure.add_artist(key)
        figure.text(0.451, 0.039, label, fontsize=9)

    suffix = f"-{args.accent}" if args.accent else ""
    filename = f"lahaina-before-after{suffix}.png"
    figure.savefig(build.OUTPUT / filename, dpi=250)
    plt.close(figure)


if __name__ == "__main__":
    main()
