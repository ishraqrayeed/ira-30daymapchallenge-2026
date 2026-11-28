# Day 29 — Raster · Lahaina

The before-and-after poster shows darker, more continuous surface tones in
several areas on August 13, especially inland north of Lahaina Harbor and along
the coast to the south. The companion maps the independently calculated change
in NBR at 20 m.

[Natural-color and dNBR triptych · 3000 × 2000](output/lahaina-triptych.png) ·
[Surface change portrait · 2400 × 3000](output/lahaina-surface-change.png) ·
[Brick-red before-and-after poster · 3000 × 2000](output/lahaina-before-after-brick-red.png) ·
[Amber before-and-after poster](output/lahaina-before-after-amber.png) ·
[Grayscale original](output/lahaina-before-after.png) ·
[dNBR companion poster](output/lahaina.png) ·
[Signed dNBR GeoTIFF](output/lahaina-dnbr.tif)

## Scene pair

[NASA Acres](https://nasaacres.github.io/maui-wildfires) documents the dates.
Both public [Earth Search L2A COGs](https://github.com/Element84/earth-search/blob/main/docs/collections/sentinel-2-l2a.md)
cover the entire Lahaina crop on Sentinel‑2A tile T04QGJ, orbit R057.

| Acquisition (UTC) | ESA product ID | Tile cloud |
| --- | --- | --- |
| [2023-08-03 21:09:39.674](https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/S2A_4QGJ_20230803_0_L2A) | `S2A_MSIL2A_20230803T210931_N0509_R057_T04QGJ_20230804T011600.SAFE` | 5.95% |
| [2023-08-13 21:09:39.752](https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/S2A_4QGJ_20230813_0_L2A) | `S2A_MSIL2A_20230813T210931_N0509_R057_T04QGJ_20230814T010129.SAFE` | 6.74% |

The 60,500-cell crop had 47 and 31 SCL cloud or cloud-shadow flags respectively.
Contains modified Copernicus Sentinel data 2023. [Copernicus Sentinel data terms](https://ewds.climate.copernicus.eu/licences/ec-sentinel).

## Triptych

All three panels share a north-up 5.4 × 8.3 km crop in EPSG:32604 and
the same Lahaina Harbor reference point. The natural-color panels use 10 m
B04/B03/B02 as RGB. Every channel uses the same stretch for both dates,
derived from the pooled 1st–99th percentiles of valid land luminance
(0.03390–0.22091), with gamma 1.65. Light gray denotes excluded image pixels.

The third panel uses the signed GeoTIFF and the same analysis margins as
the portrait. It applies the portrait’s continuous ramp to positive land
dNBR on the native 20 m grid, with the same 0.60 display cap. Neutral gray
represents zero or negative values. Stipple identifies excluded land.

## Surface change portrait

The dated panels use matching 3.4 × 1.34 km windows centered near Lahaina Harbor
and the same visible-light method as the landscape poster. Their shared
2nd–98th percentile land stretch is 0.04688–0.22009. The large map uses the
signed 20 m dNBR grid and the existing analysis margins, with the comparison
window outlined and extra map space west of the coast for the takeaway.

Positive dNBR uses a continuous pale-rose-to-brick ramp with a power of 1.32
and a display cap of 0.60. Neutral gray represents zero or negative dNBR.
Stipple represents masked land. Of 75,301 valid land cells in the full map,
5,939 have dNBR ≥0.30. Of these, 5,052 (85%) are within 1 km of the mapped
shoreline and 1,195 are within 1 km of Lahaina Harbor. The 0.30 threshold was
used to check the spatial pattern. The map shows the continuous spectral
signal across valid land.

## Before-and-after poster

Both panels use the same north-up 8.2 × 9 km crop and native 10 m grid in
EPSG:32604. Natural-color surface reflectance (B04, B03, B02 as RGB) is
converted to grayscale with weights 0.2126, 0.7152, and 0.0722. The Hawaiʻi
Statewide GIS shoreline identifies land for the pooled 2nd–98th percentile
stretch (0.03766–0.17984 reflectance). Both panels use this exact mapping.

Each panel masks its own SCL cloud, cirrus, cloud shadow, snow/ice, defective
and NoData cells, and invalid visible-band DNs. Stipple marks 736 native 10 m
pixels on August 3 and 344 on August 13. At 20 m, the SCL flagged 123 cloud and
61 shadow cells on August 3 and 86 cloud and zero shadow cells on August 13.
Most August 3 cloud flags and all its shadow flags lie near the north edge.
August 13 cloud flags are scattered, mostly in the southern half. Neither
scene has SCL NoData in the crop. SCL class 2 (dark area pixels) is retained
for the visible comparison. Interpret surface tones around masked areas
cautiously.

## Accent overlays

The August 13 panel highlights valid 20 m cells with strictly positive
**dNBR > 0.30** in muted brick red (`#C65A50`, 65% opacity) or amber
(`#E5A84B`, 58% opacity). Both versions highlight the same cells. The threshold was
chosen for display so the stronger spectral changes stand out at thumbnail
size. The overlay uses the same full-scene dNBR grid as the companion, including
the signed GeoTIFF within its footprint and the same-scene margins. A cell is
eligible only if it avoids the mapped water polygon and all four of its visible
10 m subpixels are valid on both dates. The 5,939 highlighted cells retain
their native edges and gaps. Both imagery panels keep the original shared crop
and grayscale stretch.

## Grid, masks and display

- Rasterio reads B8A (near infrared), B12 (SWIR), and SCL on their shared native
  20 m grid, WGS 84 / UTM 4N (EPSG:32604), 220 × 275 cells. The COGs already
  incorporate the BOA offset. The code multiplies valid DNs by 0.0001 and
  ignores the conflicting asset offset of −0.1, which would turn the dark
  ocean reflectances negative. B03 and B08 also use that scale on their
  native 10 m grid.
- Either date can invalidate a cell. Retain SCL 4, 5 and 7 and reject a one-cell
  buffer around SCL cloud, cirrus and cloud shadow. Reject SCL water and
  cells with any 10 m subpixel where B08 < 0.09 and B08 < B03, plus a one-cell
  buffer for mixed shoreline pixels. Also reject invalid DNs or nonpositive
  NBR denominators. In the large inland gap in the original poster, all
  1,135 masked land cells carry SCL class 2 (dark area pixels) on at least
  one date. The water and cloud buffers account for none of those cells.
  The inset indicates unavailable land with stipple.
- NBR = (B8A − B12) / (B8A + B12). The GeoTIFF stores August 3 NBR minus
  August 13 NBR as signed float32 with NoData −9999. The 33,590 retained cells
  span −0.136 to +0.957. The inset covers 8.2 × 9 km. It reads the original
  TIFF on its exact grid and computes the margins from the same scenes and
  masks. Positive values use a continuous gamma-1.55 grayscale ramp capped
  at 0.60 (167 inset cells). Zero and negative values take the near-white land
  fill. Nearest-neighbor display preserves native 20 m cell edges.
- The flat land and ocean fills use the Hawaiʻi Statewide GIS Program’s Maui
  land polygon, including the harbor basin. [Coastline layer and metadata](https://geodata.hawaii.gov/arcgis/rest/services/Terrestrial/MapServer/3).
- Coastal B08 water edges favored zero shift when tested against shifts up to
  30 m, with a near tie at a diagonal 10 m shift. The harbor entrance and
  shoreline were inspected at native display scale. The [harbor reference point](https://waterqualitydata.epa.gov/provider/STORET/HUIWAIOLA_WQX/HUIWAIOLA_WQX-LLH/)
  is masked. All 143 cap-reaching cells in the original TIFF were classified as
  vegetation before the fire and fell outside both buffered masks. Twenty lie
  within 60 m of detected water and one within 60 m of flagged cloud or shadow,
  so interpret changes near those boundaries cautiously.

## Reproduce

Install Rasterio, NumPy, Shapely, and Matplotlib 3.6 or later. From the repo root:

- `python3 maps/day29-raster/triptych.py` renders the landscape triptych.
- `python3 maps/day29-raster/surface_change.py` renders the surface change portrait.
- `python3 maps/day29-raster/before_after.py` renders the grayscale comparison.
  Add `--brick-red` or `--amber` to render the corresponding highlighted version.
- `python3 maps/day29-raster/build.py` renders the dNBR companion. Add
  `--rebuild-raster` to regenerate the signed GeoTIFF.

The scripts cache public raster windows and the shoreline under
`data/raw/day29-raster/`.
