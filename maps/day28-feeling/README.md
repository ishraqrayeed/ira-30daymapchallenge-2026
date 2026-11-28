# Day 28 — Feeling

## City of Mosques

*Dhaka at the evening call to prayer.* Where do the lights gather as mapped mosques across Dhaka come into view?

[Watch the animation](index.html) · [Download the 30-second MP4](output/city-of-mosques.mp4) · [Download the fully lit PNG poster](output/city-of-mosques.png) · [Data QA](map.qa.json)

### Map data

- **1,452 mapped mosques across 117.5718 sq mi**, or **12.3 mapped mosques per sq mi**. The 2026-11-27 21:21:21 UTC [Geofabrik Bangladesh extract](https://download.geofabrik.de/asia/bangladesh.html) comes from [OpenStreetMap contributors under ODbL](https://www.openstreetmap.org/copyright). OSM coverage varies by neighborhood. The figure describes mapped sites.
- The outline, spatial filter and area use the [same analytical union of Dhaka North and South](../day03-polygons/dhaka_city_boundary.geojson) as Day 3. The boundary comes from Bangladesh Bureau of Statistics via [OCHA / HDX COD-AB v03](https://data.humdata.org/dataset/cod-ab-bgd), licensed [CC BY-IGO](https://creativecommons.org/licenses/by/3.0/igo/). Distance and area calculations use UTM zone 46N.
- The selection includes mosque-tagged buildings and places of worship tagged Muslim. Nodes use their mapped coordinates, and ways and multipolygon relations use an interior point. The boundary contains 1,539 qualifying records before deduplication. The rules prefer footprints over nodes, combine strongly overlapping footprints, and compare nearby matches by normalized names. The QA file lists the 87 removed records and the surviving IDs. The retained set contains 940 nodes, 511 ways and one relation.
- The staggered halo timing is illustrative. The 0–4 s opening introduces a few lights, small groups follow through 23 s, and all lights stay on through 30 s. Feathered edges move around fixed centers, and a soft brightness limit keeps overlapping halos from obscuring individual sites. Minor roads are subdued outside the city.

### Audio

[Urban4-Light-rain-mosque-calls.wav](https://freesound.org/people/urbanson4/sounds/319503/) by urbanson4, recorded in Khulna, Bangladesh, and uploaded August 12, 2015 under CC0. The soundtrack uses the public [high-quality preview](https://cdn.freesound.org/previews/319/319503_5433844-hq.mp3) of the recording. The continuous source excerpt runs from **03:32.800 to 04:02.800** and starts with frame one. Its original ambience is preserved.

### Reproduce locally

With Python 3.11+, osmium, Shapely, pyproj, NumPy, Pillow, FFmpeg and the macOS system fonts listed in render.py:

```sh
python3 maps/day28-feeling/prepare_data.py data/raw/day28-feeling/bangladesh.osm.pbf
python3 maps/day28-feeling/render.py data/raw/day28-feeling/recording.mp3
python3 scripts/preview_map.py --directory maps/day28-feeling
```

Use the snapshot listed in map.qa.json to reproduce the count. The renderer also accepts the original WAV. The MP4 is 1920 × 1080 at 30 fps with H.264 video and AAC audio.

Add `--review-dir /tmp/day28-review --frames-only` to the render command to inspect stills, including the peak at 23 seconds.
Use `--poster maps/day28-feeling/output/city-of-mosques.png` to export the peak frame as a PNG.
