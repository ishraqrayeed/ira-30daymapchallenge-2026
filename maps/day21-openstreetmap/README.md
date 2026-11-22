# Day 21 · OpenStreetMap

## New York by Ferry

Where do the East River and Astoria ferries cross paths over a weekday? This map
replays scheduled service on **Wednesday, November 18, 2026**. A boat enters at
its first departure and leaves at its final arrival. Between stops, the replay
estimates location by distance along the mapped path. Play advances 10 timetable minutes
per real second.

| Scheduled service | Trips |
| --- | ---: |
| East River Local | 23 |
| East River A | 37 |
| East River B | 38 |
| East River Hunters Point shuttle | 2 |
| **East River total** | **100** |
| **Astoria total** | **39** |

Service runs from 6:03 AM to 9:39 PM NYC time. Nine trips run simultaneously
at the first daily peak, 6:51–6:54 AM. The map opens at 8:18 AM during another
nine-trip interval ending at 8:25 AM. An independent count of trip windows at
8:18 AM found six East River and three Astoria trips. The feed has no positive
scheduled dwell intervals or after-midnight trips on this date. Both cases are
covered by synthetic replay tests.

### Data and checks

- The [NYC Ferry developer feed and terms](https://www.ferry.nyc/developer-tools/)
  apply to GTFS version 20261112, retrieved November 21 NYC time. The feed
  declares coverage November 2, 2026 through December 31, 2027. The calendar
  selects service ID 1 for November 18, with no exception on that date.
- Sample stop-by-stop times match the [official East River weekday timetable](https://www.ferry.nyc/routes-and-schedules/east-river/)
  for A, B, and Local in both directions plus the early shuttle. Astoria samples
  in both directions match the [official winter timetable](https://images.ferry.nyc/wp-content/uploads/2026/10/29164134/110226_Winter_Schedule_Web-AST-.pdf).
  The sampled rows are recorded in [the replay test](../../tests/test_ferry_replay.mjs).
- Ferry ways, route relations, and terminals came from the checked-in Overpass
  query using the November 22 00:45 UTC OSM snapshot. Streets and shorelines came
  from the [BBBike New York OSM extract](https://download.bbbike.org/osm/bbbike/NewYork/)
  retrieved November 18. © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
  ODbL. The PBF SHA-256 is
  `dccb5cee6c7c3b852d0dddabc24d006d90a8b750b4aac9abbecc76dc6b86d97d`.
- Geometry is matched by direction and ordered stop pattern in UTM zone 18N.
  All nine directional patterns use OSM paths. A 13.7 m join at the Brooklyn
  Navy Yard floating landing closes a gap between mapped Astoria approaches in
  both directions. The join and all route legs pass the coastline intersection
  check. There are no GTFS shape substitutions or unresolved gaps. At Pier 11
  the OSM sailing path reaches a mapped berth about 96 m from the GTFS terminal
  coordinate. The map places the Pier 11 dot and label at that OSM berth.
  The [QA report](map.qa.json) records sources, offsets, and
  all peak intervals.

The display network uses the Local and Astoria northbound paths as trunks and
merges variant stretches within 65 m of the route already drawn. Larger
divergences remain visible as branches. Opposing pixel offsets make the route
colors legible where they share the river. Boat motion and wakes use the
original timetable legs.

### Run locally

```sh
python3 scripts/preview_map.py --directory maps/day21-openstreetmap
node tests/test_ferry_replay.mjs
```

The map serves its geography, schedule, fonts, and MapLibre from local files.

### Rebuild the assets

Use the repository Python dependencies. For exact reproduction, use the pinned
source files with the SHA-256 checksums in the QA report and above. The public
endpoints serve newer snapshots over time.

```sh
mkdir -p data/raw/day21-openstreetmap
curl -fL https://nycferry.connexionz.net/rtt/public/resource/gtfs.zip \
  -o data/raw/day21-openstreetmap/gtfs.zip
curl -fG https://overpass-api.de/api/interpreter \
  --data-urlencode data@maps/day21-openstreetmap/ferries.overpass \
  -o data/raw/day21-openstreetmap/overpass.json
python3 maps/day21-openstreetmap/extract_osm.py /path/to/NewYork.osm.pbf data/raw/day21-openstreetmap
python3 maps/day21-openstreetmap/preprocess.py
```
