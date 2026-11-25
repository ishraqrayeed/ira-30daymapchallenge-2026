# Day 25 · Is This a Map?

## How Did the Weasley Clock Work?

### A Simple Spatial Join.

People often wonder how Molly Weasley’s clock knows where everyone is.
Magical whereabouts are known, and magical places have boundaries. Put the
two together and the hands know where to turn. Can something tell us where
everyone is without looking like a conventional map?

**An imaginative GIS interpretation of the Weasley clock using simulated family
whereabouts, geographic boundaries, and spatial joins.**

[OpenWizardMap, the earlier Day 25 Hogwarts map](archive/openwizardmap/index.html), is archived in this directory with its data and posters.

## Story and references

The [official clock entry](https://www.harrypotter.com/fact-file/objects/the-weasley-clock)
identifies the Burrow instrument and nine hands. The eight dial categories
come from *Harry Potter and the Goblet of Fire*, chapter 10. The
[film reference](https://www.hp-lexicon.org/thing/weasley-grandfather-clock/)
describes the portrait and spoon hands visible in *Chamber of Secrets*.
[MinaLima’s prop artwork](https://minalima.com/product/the-weasley-family-clock/)
provides a reference from a later film. The original case takes cues from a
[Victorian walnut mantel clock](https://collections.museumofthehome.org.uk/object16002).
The cameo illustrations are original drawings, and the case is a new Blender
model.

The [official Weasley family overview](https://www.harrypotter.com/features/growing-up-a-weasley-a-tale-of-six-brothers-and-one-sister)
and the [family timeline](https://www.hp-lexicon.org/timeline/character-timelines/weasley-family-timeline/)
provide context for the 1994–95 school year. Arthur and Percy work at the
[Ministry](https://www.harrypotter.com/fact-file/locations/the-ministry-of-magic).
Bill is a Gringotts curse-breaker in Egypt, Charlie works with dragons in
Romania, and Fred, George, Ron, and Ginny attend Hogwarts. Each hand’s length
uses relative age bands. The parents have the longest hands, followed by Bill,
Charlie, Percy, the twins at equal lengths, Ron, and Ginny. See the
[age-order references](https://www.hp-lexicon.org/2004/05/02/the-age-of-the-weasleys/).
The small Arthur/Molly length difference is a design choice within the parent
band.

February 16, 1995 is an imagined day with one fictional incident at the Romanian Dragon Reserve. Percy starts at the Burrow
with Arthur and Molly. The students remain at the school. Bill remains in Egypt. Home means his quarters there, and Work
means the Gringotts field site. He walks between them. Charlie takes a broom
to the reserve, Arthur
Apparates, and Percy uses the Floo Network. The exact date, workplaces,
positions, commutes, and timing are scenario assumptions. Coordinates are
illustrative sites in Devon, the Scottish Highlands, London, Romania, and
Egypt. They do not assert canonical or real establishments.

## Geography and classification

The regional atlas uses [Natural Earth](https://www.naturalearthdata.com/),
public-domain country geometry reused from the repository’s Day 12 build.
The geometry is present-day geographic context. The map uses a WGS84
Lambert conformal conic projection with standard parallels at 32°N and 60°N,
an origin of 47°N and 12°E, and projected distances in meters. Geofence
radii range from 240 to 1,600 m.

Python creates seven fictional domains with Shapely and samples all nine
family members at one-minute intervals. GeoPandas performs a left
point-in-polygon join in the projected CRS. The point/polygon
`intersects` predicate includes the boundary edge. Membership eligibility
is applied before resolving overlapping domains in the order Hospital,
Prison, eligible Home, School, and Work, with ties broken by stable place
ID. Explicit Mortal Peril and Lost override the result. An unmatched
person in active transit is Travelling, and unmatched stationary records
are Unresolved. Eight changing polygons represent the escaped dragon’s hazard domain. A
second spatial join intersects whereabouts with the hazard polygons and
then filters each match to its half-open validity interval and named direct
threat. Its highest-priority Mortal Peril result applies only to Charlie
from 13:30 through 14:15 GMT. At 14:16 the hazard ends and the ordinary
join returns him to Work. No other family member triggers the override.
The joined record retains the reserve place ID while Charlie is in peril.

Magical jumps have an explicitly missing in-between position. The portraits
dissolve at departure and reappear at arrival without an interpolated line.
Walking and broomstick paths use interpolated simulated vertices. Portraits
for exact co-locations are arranged beside the shared map anchor as a display
device. During a magical arrival at an occupied place, the arriving portrait
appears just above that anchor so both people remain visible. Analytical buffers retain their true projected sizes. Fixed gold circles
symbolize the domains at atlas scale. An entry pulse precedes the clock
hand's turn, with an emerald tint for Floo arrivals. The crimson ring shape
comes from the analytical hazard polygon. Its display magnifies the
geometry about the reserve anchor and visually blends consecutive ring
shapes, while classification uses the unscaled polygon valid at that minute.

The clock and atlas read the same minute samples and change events.
The storyboard compresses the day to 20 seconds and gives the one-minute
magical transitions extra screen time. London uses GMT on the chosen date,
and Bill’s Cairo and Charlie’s Bucharest timestamps are UTC+02:00. Stable
angular offsets fan the hands out inside their correct sectors. Direction
conveys category, length conveys relative age, and each movement follows
the shortest angular route. The web and video compositions briefly fade a moving
portrait when it passes behind an occupied region, keeping the settled names
readable throughout the sweep.

## Outputs and schemas

| File in `data/processed/` | Contents |
| --- | --- |
| `locations.geojson` | WGS84 center points with place ID, category, membership, descriptive region, fictional flag, and radius. |
| `geofences.geojson` | WGS84 polygons derived from projected buffers, with the same properties. |
| `hazards.geojson` | Eight WGS84 hazard polygons with ID, type, validity interval, severity, and directly threatened person. |
| `trajectories.geojson` | WGS84 lines for walking and broomstick segments, with person, mode, and departure/arrival minute. |
| `family_positions.csv` | 12,960 samples with stable person ID, London and local timestamps, lon/lat, movement, mode, context, endpoints, matched place ID, and category. |
| `clock_events.json` | Initial states and subsequent category changes, ordered by minute and person. |
| `clock_states.json` | Per-person records `[minute, category, place ID, projected XY or null, mode, origin ID, destination ID]`. Identical consecutive records are compressed. |
| `simulation_metadata.json` | Date, CRS, cast, dial, representative places, age-ranked lengths, sector angles, poster minute, and cinematic timing knots. |
| `atlas.json` | Projected SVG outlines and view bounds from Natural Earth. |

The [4320 × 2430 poster](output/weasley-clock-poster.png) and
[poster PDF](output/weasley-clock-poster.pdf) show the actual 13:51 GMT state during the dragon incident.
The [LinkedIn poster](output/weasley-clock-linkedin.png) uses the same 4320 × 2430
side-by-side desktop composition.
The [cinematic animation](output/weasley-clock-animation.mp4) and
[LinkedIn video](output/weasley-clock-linkedin.mp4) are silent 20-second H.264
exports at 3840 × 2160 and 30 fps. The cut shows Arthur leaving for work, Charlie’s danger
and recovery, and Arthur returning home. The interactive scrubber retains
every hour of the simulated day.

## Reproduce

From the repository root:

```sh
python3 -m pip install geopandas 'shapely>=2' numpy pandas pyproj matplotlib
python3 maps/day25-is-this-a-map/scripts/simulate.py
python3 -m unittest discover -s maps/day25-is-this-a-map/scripts -p test_simulate.py -v
python3 maps/day25-is-this-a-map/scripts/render_cameos.py
blender -b --python-exit-code 1 --python maps/day25-is-this-a-map/blender/build_clock.py -- --resolution 2600 --samples 28
python3 scripts/preview_map.py --directory maps/day25-is-this-a-map --port 8025
```

The Blender script creates a keyframed [model](assets/models/weasley-clock.blend),
a [Cycles reference frame](assets/textures/clock-proof.png),
and a high-resolution case render. The browser uses that baked wood, brass,
and enamel with independently addressable Three.js hand shafts. The headless
export uses equivalent SVG shafts over the same Blender render. All
compositions share the same angles, portraits, and geographic timeline.

With the preview running, install Playwright and Chromium, and make FFmpeg
available on PATH. Then run:

```sh
node maps/day25-is-this-a-map/scripts/export.cjs --posters --videos
python3 scripts/build_pages.py
```

The parchment atlas uses IM Fell English and EB Garamond, with a seeded paper grain.
On desktop, a three-row grid fits the header, illustrations, and controls to the
browser viewport. Notes open from the timeline.

The web preview supports playback, replay, minute scrubbing, playback speed,
and reduced-motion preferences. Add `?arthur` to start shortly before Arthur
returns to the Burrow. Add `?charlie` to watch the broom commute or `?dragon` to replay the incident. On narrow
screens, the panels stack.

This unofficial, fan-inspired project has no affiliation with the Harry
Potter rights holders. The GIS interpretation is imaginative and noncanonical.
Three.js is MIT. IM Fell English and EB Garamond use OFL-1.1, as do Playfair
Display and Noto Sans in the Blender scene. License notices
are included with the assets.
