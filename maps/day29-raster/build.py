"""Build the Day 29 poster and signed dNBR raster from public Sentinel-2 COGs."""

import argparse
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, Normalize
from matplotlib.path import Path as PlotPath
from matplotlib.patches import PathPatch
import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.transform import from_origin
from rasterio.warp import transform, transform_geom
from rasterio.windows import Window, from_bounds
from shapely.geometry import box, shape
from shapely.geometry.polygon import orient

DAY = Path(__file__).resolve().parent
CACHE = DAY.parents[1] / "data/raw/day29-raster"
OUTPUT = DAY / "output"
CATALOG = "https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items"
DAYS = ("03", "13")
BOUNDS = (739700, 2307640, 744100, 2313140)
MAP_BOUNDS = (737420, 2305260, 745620, 2314260)
SHORELINE_URL = "https://geodata.hawaii.gov/arcgis/rest/services/Terrestrial/MapServer/3/query"
HARBOR = (-156.678624, 20.871933)
LAND_GRAY = 0.981
OCEAN_GRAY = 0.855
CRS = "EPSG:32604"
BANDS = {"green": 10, "nir": 10, "nir08": 20, "swir22": 20, "scl": 20}
CAP = 0.60
INK_FLOOR = 0.045
GAMMA = 1.55
NODATA = -9999


def load_scene(day, bounds=BOUNDS, bands_by_resolution=None):
    selected_bands = BANDS if bands_by_resolution is None else bands_by_resolution
    scene_id = f"S2A_4QGJ_202308{day}_0_L2A"
    metadata_path = CACHE / f"{day}.json"
    if not metadata_path.exists():
        with urlopen(f"{CATALOG}/{scene_id}", timeout=30) as response:
            metadata_path.write_bytes(response.read())
    item = json.loads(metadata_path.read_text())
    props = item["properties"]
    if item["id"] != scene_id or not props["datetime"].startswith(f"2023-08-{day}T"):
        raise ValueError(f"Unexpected acquisition: {item['id']}")
    print(scene_id, props["datetime"], f"{props['eo:cloud_cover']:.2f}% tile cloud")
    cache_key = f"{day}-" + "-".join(map(str, bounds)) if bounds != BOUNDS else day
    if bands_by_resolution is not None:
        cache_key += "-" + "-".join(sorted(selected_bands))
    cache_path = CACHE / f"{cache_key}.npz"
    if not cache_path.exists():
        arrays = {}
        west, south, east, north = bounds
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT=30):
            for key, resolution in selected_bands.items():
                with rasterio.open(item["assets"][key]["href"]) as source:
                    window = from_bounds(*bounds, source.transform)
                    expected = from_origin(west, north, resolution, resolution)
                    if (source.crs.to_string() != CRS
                            or source.window_transform(window) != expected
                            or window.intersection(Window(
                                0, 0, source.width, source.height)) != window):
                        raise ValueError(f"Invalid source grid or bounds for {scene_id} {key}")
                    band = source.read(1, window=window)
                    if band.shape != ((north - south) // resolution, (east - west) // resolution):
                        raise ValueError(f"Incomplete window for {scene_id} {key}")
                    arrays[key] = band
        np.savez_compressed(cache_path, **arrays)

    with np.load(cache_path) as cached:
        bands = dict(cached)
    for key in bands.keys() - {"scl"}:
        raw = bands[key]
        scale = item["assets"][key]["raster:bands"][0]["scale"]
        # For these pinned COGs, BOA was corrected during conversion.
        # The stale -0.1 asset field would make dark land/ocean negative.
        if not props["earthsearch:boa_offset_applied"] or scale != 0.0001:
            raise ValueError(f"Unexpected radiometry for {scene_id} {key}")
        bands[key] = np.where(raw > 0, raw.astype("float32") * scale, np.nan)
    return bands


def any_subpixel(mask):
    rows, columns = mask.shape
    return mask.reshape(rows // 2, 2, columns // 2, 2).any(axis=(1, 3))


def expand(mask):
    """Return a one-pixel, eight-neighbor buffer without wrapping at the edges."""
    rows, columns = mask.shape
    padded = np.pad(mask, 1)
    return np.logical_or.reduce([
        padded[row:row + rows, col:col + columns]
        for row in range(3) for col in range(3)
    ])


def optical_water(scene):
    """Identify dark water and shallows at the 10 m shoreline."""
    return (scene["nir"] < 0.09) & (scene["nir"] < scene["green"])


def nbr(scene):
    nir, swir = scene["nir08"], scene["swir22"]
    total = nir + swir
    return np.divide(nir - swir, total, out=np.full_like(total, np.nan), where=total > 0)


def masks(before, after):
    water = (any_subpixel(optical_water(before) | optical_water(after))
             | (before["scl"] == 6) | (after["scl"] == 6))
    cloud = np.isin(before["scl"], (3, 8, 9, 10)) | np.isin(after["scl"], (3, 8, 9, 10))
    dark = (before["scl"] == 2) | (after["scl"] == 2)
    invalid_scl = (~np.isin(before["scl"], (4, 5, 7))
                   | ~np.isin(after["scl"], (4, 5, 7)))
    return expand(water), expand(cloud), dark, invalid_scl


def analyze(before, after):
    water, cloud, _, invalid_scl = masks(before, after)
    values = nbr(before) - nbr(after)
    values[~np.isfinite(values) | water | cloud | invalid_scl] = np.nan
    return values


def save_raster(values):
    west, _, _, north = BOUNDS
    with rasterio.open(
        OUTPUT / "lahaina-dnbr.tif", "w", driver="GTiff",
        width=values.shape[1], height=values.shape[0], count=1,
        crs=CRS, transform=from_origin(west, north, 20, 20),
        dtype="float32", nodata=NODATA, compress="deflate", predictor=3,
    ) as target:
        target.write(np.where(np.isfinite(values), values, NODATA), 1)
        target.set_band_description(1, "Signed dNBR (Aug 3 minus Aug 13, 2023)")
        target.update_tags(
            before="S2A_4QGJ_20230803_0_L2A", after="S2A_4QGJ_20230813_0_L2A",
            source="Modified Copernicus Sentinel data 2023, Earth Search",
        )


def load_shoreline():
    cache_path = CACHE / "shoreline.geojson"
    if not cache_path.exists():
        query = urlencode({
            "where": "1=1", "geometry": "-156.73,20.82,-156.62,20.93",
            "geometryType": "esriGeometryEnvelope", "inSR": 4326,
            "outSR": 4326, "outFields": "*", "f": "geojson",
        })
        with urlopen(f"{SHORELINE_URL}?{query}", timeout=30) as response:
            cache_path.write_bytes(response.read())
    data = json.loads(cache_path.read_text())
    land = next(feature["geometry"] for feature in data["features"]
                if feature["properties"]["isle"] == "Maui"
                and feature["properties"]["water"] == 0)
    return shape(transform_geom("EPSG:4326", CRS, land)).intersection(box(*MAP_BOUNDS))


def land_patch(land):
    polygons = [land] if land.geom_type == "Polygon" else land.geoms
    return PathPatch(PlotPath.make_compound_path(*[
        PlotPath(np.asarray(ring.coords), closed=True)
        for polygon in polygons
        for oriented in (orient(polygon),)
        for ring in (oriented.exterior, *oriented.interiors)
    ]), facecolor=str(LAND_GRAY), edgecolor="none")


def load_map_values():
    west, south, east, north = MAP_BOUNDS
    grid = from_origin(west, north, 20, 20)
    # The old crop cuts the change band at both edges. Extend it using the same
    # scenes and masks, then insert the delivered raster on its exact cell grid.
    before, after = (load_scene(day, MAP_BOUNDS) for day in DAYS)
    values = analyze(before, after)
    with rasterio.open(OUTPUT / "lahaina-dnbr.tif") as source:
        x, y = ~grid * (source.bounds.left, source.bounds.top)
        if (source.crs.to_string() != CRS or source.res != (20, 20)
                or source.transform.e != -20 or x != int(x) or y != int(y)):
            raise ValueError("The delivered raster does not align with the inset grid.")
        row, column = int(y), int(x)
        values[row:row + source.height, column:column + source.width] = (
            source.read(1, masked=True).filled(np.nan)
        )
    return values, grid, (before, after)


def shade(fraction):
    return LAND_GRAY - (LAND_GRAY - INK_FLOOR) * fraction ** GAMMA


def render(values, grid, land, scenes):
    west, south, east, north = MAP_BOUNDS
    on_land = geometry_mask([land], values.shape, grid, invert=True)
    masked_land = on_land & ~np.isfinite(values)
    water, cloud, dark, invalid_scl = masks(*scenes)
    # Count the masks in the inland gap visible in the original poster.
    gap = from_bounds(741520, 2311020, 742440, 2313020, grid).toslices()
    print("Inland gap, masked cells / dark SCL / water buffer / cloud buffer:",
          np.count_nonzero(masked_land[gap]),
          *(np.count_nonzero((masked_land & cause)[gap]) for cause in (dark, water, cloud)))
    other = ~(water | cloud | invalid_scl)
    print("Masked land:", np.count_nonzero(masked_land),
          "including invalid reflectance or preserved crop edges:",
          np.count_nonzero(masked_land & other))
    print("Inset cells at display cap:", np.count_nonzero(values >= CAP))

    figure = plt.figure(figsize=(8, 10), dpi=300, facecolor="white")
    left, width, bottom = 0.10, 0.80, 0.127
    height = 0.8 * width * (north - south) / (east - west)
    ax = figure.add_axes((left, bottom, width, height), facecolor=str(OCEAN_GRAY))
    ax.set(xlim=(west, east), ylim=(south, north), aspect="equal", xticks=[], yticks=[])
    ax.spines[:].set_visible(False)
    shoreline = ax.add_patch(land_patch(land))

    ramp = ListedColormap(np.repeat(shade(np.linspace(0, 1, 1024))[:, None], 3, axis=1))
    norm = Normalize(0, CAP, clip=True)
    change = np.ma.masked_where(~np.isfinite(values) | (values <= 0), values)
    ax.imshow(change, extent=(west, east, south, north), interpolation="nearest",
              cmap=ramp, norm=norm, zorder=2)

    # One small dot per masked land cell, clipped to the mapped vector shore.
    rows, columns = np.where(masked_land)
    dots = ax.scatter(west + 20 * (columns + .5), north - 20 * (rows + .5),
                      s=0.21, linewidths=0, color="0.66", zorder=3)
    dots.set_clip_path(shoreline)

    x, y = transform("EPSG:4326", CRS, [HARBOR[0]], [HARBOR[1]])
    ax.annotate("Lahaina Harbor", xy=(x[0], y[0]), xytext=(-14, 0),
                textcoords="offset points", ha="right", va="center",
                fontsize=9, color="0.13", zorder=4,
                arrowprops={"arrowstyle": "-", "color": "0.22", "lw": 0.6,
                            "shrinkA": 4, "shrinkB": 2})

    # Align the actual left ink edge of the serif L with the map and footer.
    figure.text(left - 0.0048, 0.904, "Lahaina", fontfamily="DejaVu Serif",
                fontsize=55, va="baseline")
    figure.text(left, 0.864, "Satellite-observed change after the August 2023 wildfire.",
                fontsize=12.5, va="baseline")

    figure.text(left, 0.106, "Satellite-observed change (dNBR)", fontsize=9.6)
    legend_axes = figure.add_axes((left, 0.083, 0.285, 0.010))
    legend = figure.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=ramp), cax=legend_axes,
                             orientation="horizontal")
    legend.outline.set_edgecolor("0.70")
    legend.outline.set_linewidth(0.3)
    legend.set_ticks([0, CAP / 3, 2 * CAP / 3, CAP],
                     labels=["0", f"{CAP / 3:.2f}", f"{2 * CAP / 3:.2f}", f"≥{CAP:.2f}"])
    legend.ax.tick_params(labelsize=8.8, length=2.1, width=0.5, pad=2)
    figure.text(0.9, 0.105, "Aug 3–13, 2023", fontsize=10, ha="right")
    figure.text(0.9, 0.083, "Contains modified Copernicus Sentinel-2 data 2023",
                fontsize=7.7, ha="right")
    figure.savefig(OUTPUT / "lahaina.png", dpi=300)
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild-raster", action="store_true",
                        help="Recreate the original signed dNBR GeoTIFF before rendering.")
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    if args.rebuild_raster or not (OUTPUT / "lahaina-dnbr.tif").exists():
        save_raster(analyze(*(load_scene(day) for day in DAYS)))
    values, grid, scenes = load_map_values()
    render(values, grid, load_shoreline(), scenes)


if __name__ == "__main__":
    main()
