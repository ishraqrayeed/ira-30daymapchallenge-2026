# Day 25 · Is This a Map?

## OpenWizardMap

**Hogwarts, mapped as if it were real.** What would the Hogwarts grounds look
like in an ordinary street map? This close crop centers the castle and its
approaches, with the Quidditch Pitch to the west and Black Lake to the east.
The southern edge of the Forbidden Forest enters the frame on the north.
Hogsmeade and its railway lie outside the published crop.

## Sources and coverage

The underlying geography is the fictional world depicted in *Hogwarts Legacy*
(2023). Public walkthroughs and guide maps were consulted on November 24, 2026.

| Source | Use |
| --- | --- |
| [Game-Maps world map](https://game-maps.com/HL/Hogwarts-Legacy-World-Map.asp) | North-up reference for the castle, lake, pitch, Hogsmeade, and regional routes. |
| [South Hogwarts Region](https://game-maps.com/HL/Region-Map-South-Hogwarts-Region.asp) | Lake shoreline, Owlery, stadium, viaduct, streams, and eastern railway corridor. |
| [North Hogwarts Region](https://game-maps.com/HL/Region-Map-North-Hogwarts-Region.asp), [Forbidden Forest](https://game-maps.com/HL/Region-Map-Forbidden-Forest.asp), and [Hogsmeade Valley](https://game-maps.com/HL/Region-Map-Hogsmeade-Valley.asp) | Canopy edges, trail fragments, and the approach to the village. |
| [Hogwarts Castle Preview Map](https://game-maps.com/HL/Hogwarts-Castle-Preview-Map.asp) | Relative layout of named buildings, courtyards, pedestrian bridges, greenhouses, and the boathouse. |
| [Hogsmeade village map](https://game-maps.com/HL/Map-Hogsmeade-Village.asp) | Reference for the wider prototype. The final extract excludes the village and station. |
| [Guides4Gamers map collection](https://guides4gamers.com/hogwarts-legacy/maps/) and [Field Guide walkthrough](https://www.gamespot.com/articles/hogwarts-legacy-field-guide-pages-castle-guide/1100-6511492/) | In-game landmark names, screenshots, station ticket office, and grounds features. |
| [Groundskeeper’s Hut guide](https://www.pushsquare.com/guides/hogwarts-legacy-all-field-guide-pages-locations) | Approximate point down the slope from the south exit. |

The vector search covered [MapGenie](https://mapgenie.io/hogwarts-legacy),
Guides4Gamers, [TH.GL](https://www.th.gl/apps/hogwarts-legacy), and
[Hogwarts.gg](https://github.com/glazk0/hogwarts.gg). These are reference
viewers or application projects. No openly licensed planimetric vector dataset
was identified. The Hogwarts.gg repository describes restricted access to its
production snapshots. Guide imagery was viewed as reference. Repository and
poster assets consist of reconstructed vectors, original rendering code and
symbols, and licensed dependencies. All source imagery remains with its
rights holders.

## Reconstruction

Hand-digitized vertices in [the source sketch](data/sketch.txt) use a regional
frame and a castle plan inset, registered approximately at the greenhouses,
boathouse, and south exit. The sketch also retains an earlier village frame
for provenance. The regional frame follows the source compass. Python,
NumPy, Shapely, and GeoPandas compile the sketches, clip them to the
final extent, and write individual GeoJSON layers.

The updated castle trace includes the Hospital Wing, a covered Clock Tower
walk, the Great Hall connection, Library Annex, gate turrets, and architectural
seams visible in the castle plan. Wall lines and courtyards distinguish
enclosures from building footprints. Additional traces capture the Flying Class
Lawn paths and north and south approaches. Local quadratic curves soften
selected waterway bends while preserving shared vertices and endpoints.
The manifest records geometry repairs and six inspected junction locations.

The fictional planar frame has an arbitrary unit. For display only, each
unit is mapped to 24 synthetic Mercator units, centered numerically at
longitude 0°, latitude 0°. PyProj produces the coordinate pairs MapLibre
expects. They describe this local drawing and must not be joined to Earth
datasets or interpreted as geographic positions or measured distances.

The reconstruction supports comparison of landmark relationships at the
illustrated scale. Castle polygons generalize a mixed-level plan. Roof
overhangs, exact wing angles, elevation, farmland boundaries, shoreline
indentations, and railway curvature have limited reference precision.
Woodland represents approximate canopy visible in the references. Building
seams and levels are generalized, and occluded sections of path are incomplete.
The Groundskeeper’s Hut is shown as an approximate point. The map has no scale bar.

## Tags and style

The GeoJSON uses OpenStreetMap conventions including `historic=castle`,
`building=greenhouse`, `natural=water`, `water=lake`, `natural=wood`,
`natural=grassland`, `barrier=wall`, `highway=footway`, and `bridge=yes`.
The Flying Class Lawn is tagged `landuse=grass`. `sport=quidditch` and
`detail=architectural` are project values.

The poster uses GeoPandas, Shapely, and Matplotlib to apply
[PrettyMaps](https://github.com/marceloprates/prettymaps)-inspired visual
layering to local vectors. MapLibre GL JS 5.6 renders the web map with the
same atlas colors and recognizable
[OpenStreetMap Carto](https://github.com/openstreetmap-carto/openstreetmap-carto)
feature hierarchy. Seeded woodland symbols, hatching, and paper grain are
decorative. Building shadows show footprint edges and carry no measured
height or solar information. The map uses no OpenStreetMap data or online
tiles. MapLibre is BSD-3-Clause. Noto Sans is OFL-1.1. Font glyphs were obtained
from OpenFreeMap. License notices are included in `vendor/`.

OpenWizardMap is an unofficial fan-made cartographic project. It has no
affiliation with OpenStreetMap, Avalanche Software, Portkey Games, or Warner
Bros. Games. Hogwarts Legacy and its setting are the property of their
respective rights holders.

## Preview, rebuild, and export

From the repository root:

```sh
python3 scripts/preview_map.py --directory maps/day25-is-this-a-map/archive/openwizardmap --port 8025
```

Open [the local preview](http://127.0.0.1:8025/index.html). Zoom and pan within
the fictional extract. Click named castle buildings, courtyards, or landmarks
to identify them. To rebuild or export:

```sh
python3 -m pip install geopandas 'shapely>=2' numpy pyproj matplotlib
python3 maps/day25-is-this-a-map/archive/openwizardmap/scripts/reconstruct.py
python3 maps/day25-is-this-a-map/archive/openwizardmap/scripts/render_poster.py --final atlas
python3 scripts/build_pages.py
```

Outputs include the [print PNG](output/openwizardmap.png), the
[LinkedIn PNG](output/openwizardmap-linkedin.png), and a
[single-page PDF](output/openwizardmap.pdf) with vector linework and text
over raster grain. The main PNG is 4410 × 4935 pixels, and the LinkedIn
PNG is 2100 × 2350 pixels. The Pages build packages the map and posters
at `/day25-is-this-a-map/archive/openwizardmap/`.
