# Day 26 — Water

## The Airport That Floats

A static, north-up 3:2 landscape poster of Lake Hood and Lake Spenard in Anchorage. The two
orange paths are derived from the E–W centreline and both point east, from
Lake Hood toward Lake Spenard. The landing changes from dashed to solid at
an illustrative touchdown over water. The takeoff changes from solid to
dashed at an illustrative liftoff over water. The paths are schematic and
represent neither recorded tracks nor published procedures.

[PNG, 3600 × 2400](output/the-airport-that-floats.png) ·
[Vector SVG](output/the-airport-that-floats.svg)

- Shorelines and channels come from OSM [Lake Hood relation 2314121](https://www.openstreetmap.org/relation/2314121)
  and [Lake Spenard way 28610353](https://www.openstreetmap.org/way/28610353).
  [Gull Island](https://www.openstreetmap.org/way/539498271) is retained as a
  hole. The processed GeoJSON records the 25 November 2026 snapshot hash and
  object versions. © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright).
- Alaska DOT&PF's [2025 diagram](https://dot.alaska.gov/anc/documents/lake-hood/Lake-Hood-Diagram-2025.pdf)
  shows the lane arrangement. The [master plan](https://dot.alaska.gov/anc/documents/lake-hood/Lake-Hood-Master-Plan-Final-Report.pdf),
  Table 2-2, gives E–W **4,541 ft**, N–S **1,930 ft**, and NW–SE **1,369 ft**.
  The diagram labels them 4,540, 1,930, and 1,370 ft. The poster uses the
  master's E–W figure.
- The approximate axes join the short-end midpoints of the OSM waterway
  footprints, then rescale to the master-plan lengths around their midpoints
  in a local WGS 84 transverse Mercator projection. They stay within the
  water, and the E–W lane passes south of Gull Island. Not for navigation.

A few mapped hangars and access roads from the same OSM snapshot are clipped
to the land near the shore and faded toward the frame edges. The floatplane
is an original illustration. Its callout leader terminates on the centre
dash of the E–W lane.

## Regenerate

With Python, GeoPandas, NumPy, Shapely and Matplotlib, run from the repo root:

    python3 maps/day26-water/render.py

Processed geometry is included. To rebuild it, download the
[OSM bounding-box extract](https://api.openstreetmap.org/api/0.6/map?bbox=-149.991,61.171,-149.931,61.192)
outside the repository and run:

    python3 maps/day26-water/prepare.py /path/to/lake-hood.osm
