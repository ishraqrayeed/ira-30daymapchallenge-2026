# Feasibility review

**Selected window** · July 13, 2026, 16:00–24:00 UTC (12:00–20:00 EDT), within
250 km of ATL. The FAA advised of possible airborne holding due to thunderstorms
from 18:00 UTC through midnight. The tracks show arrivals circling in several
distinct areas around Atlanta. [FAA advisory 082](https://www.fly.faa.gov/adv/adv_otherdis?adv_date=07132026&advn=82)

| Measure | Count |
| --- | ---: |
| Extracted observations, 500–33,000 ft | 668,478 |
| Extracted observations, 3,000–30,000 ft | 429,557 |
| Unique aircraft identifiers in the extract | 1,708 |
| Valid unique ADS-B observations | 661,868 |
| Reconstructed trajectory segments | 2,828 |
| Eligible segments after duration and observation-count screening | 2,392 |
| Likely ATL arrivals | 540 |
| Observations in likely arrivals | 197,595 |
| Suspected holding events | 15 |
| Strong geometry under the automated score | 8 |
| Aircraft with suspected holding events | 14 |

One flight can produce multiple reconstructed segments when coverage breaks.
The extract spans 16:00:00.080–23:59:59.960 UTC. The median interval between
arrival observations is 3.83 seconds and the 95th percentile is 19.51 seconds.
Four gaps exceed 35 seconds, all outside detected events.
[QA metrics](qa.json) · [Exact query and extraction provenance](extraction.json)

## Visual validation

The diagnostic map shows all 540 likely arrivals in blue and the 15 flagged
intervals in orange. The [individual profiles](diagnostics/) show the observed
geometry, altitude, position-derived course and position-derived ground speed
with up to three minutes of context on each side.

![Diagnostic map of ATL arrivals and suspected holding events](diagnostics/arrivals-250km.png)

I inspected all 15 event profiles. Eleven of the twelve events in the proposed
**17:50–19:45 UTC** replay window show convincing holding-like geometry. The
twelfth, DAL131, has a racetrack shape but is still descending during its entry,
which makes its boundaries less certain. The twelve events involve eleven
aircraft. This window captures the densest period of overlapping events and
shows aircraft approaching before the first flagged loop.

| Example | Visual evidence |
| --- | --- |
| [DAL1704](diagnostics/event-01-accd18.png) | Repeated right-hand racetrack northwest of ATL, about 21.4 minutes at 20,000 ft. The flagged interval covered 209.5 km with about 2.5 circuits. |
| [DAL2908](diagnostics/event-09-ac8d3c.png) | Two right-hand circuits at the same site over 16.2 minutes, at about 26,000 ft then 25,000 ft. A later flagged interval at the same site follows a gap in the detected loop sequence. |
| [DAL721](diagnostics/event-04-a99b83.png) and [DAL8772](diagnostics/event-08-a8ded6.png) | Offset right-hand racetracks southwest of ATL during overlapping minutes, at roughly 14,850 ft and 24,000 ft respectively. |
| [DAL761](diagnostics/event-07-a40694.png) | Nearly circular right-hand track at about 13,850 ft, followed by descent and continued inbound movement. |
| [DAL346](diagnostics/event-03-a042d5.png) | Left-hand loop at about 26,000 ft on the western approach side. |
| [DAL131](diagnostics/event-14-ab8862.png) and [ASA334](diagnostics/event-13-a300a9.png) | Plausible racetracks whose flagged windows include entry descent. |
| [DAL2063](diagnostics/event-15-a3c15d.png) | Stable altitude and an irregular loop that leaves more room for radar vectoring. |

Checks confirmed unique flight/timestamp pairs, observed event start and end
positions, no overlapping events within a flight, and no in-event observation
gaps above 35 seconds. All event observations are within the geographic and
altitude limits. Recalculation from the observations reproduced the reported
event distances and durations.

## Source feasibility

| Source | Result |
| --- | --- |
| [ADSB.exposed](https://adsb.exposed/) | Verified a schema read and successful date, time, altitude and geographic filtering against the public read-only ClickHouse endpoint. The selected query limits the full-detail table to the adsb.lol feed. The 53 MiB extract compressed to about 12 MiB as local Parquet. Access and retention can change. [Query implementation](https://github.com/ClickHouse/adsb.exposed) |
| [adsb.lol](https://www.adsb.lol/) | Direct historical heatmap requests returned HTTP 403 from this network for older and recent dates. The separate public GitHub archive remained reachable. |
| [adsb.lol globe_history](https://github.com/adsblol/globe_history) | Verified the July 3 release manifest and HTTP 206 for the first 1 KiB of an archive part. The two worldwide parts total 3.90 GB. An archive reader can select byte ranges using the heatmap index and aircraft partitions. The server-side regional query eliminated the need for that download. |
| [OpenSky scientific datasets](https://opensky-network.org/data/scientific) | The public weekly state-vector series and March 2026 snapshot fall outside the screened dates. Flexible historical queries use the controlled-access [Trino service](https://opensky-network.org/data/trino). |
| [ADS-B Exchange samples](https://www.adsbexchange.com/data-products/sample-data/) | Public evaluation traces cover the first day of each month, with aircraft/day partitions for those sample days. Other dates require the commercial archive. |

## Other dates screened

| UTC window | Extracted rows | Likely ATL arrivals | Candidate events | Weather evidence |
| --- | ---: | ---: | ---: | --- |
| July 3, 16:00–24:00 | 686,086 | 419 | 4 | [FAA holding-delay and ground-stop advisory](https://www.fly.faa.gov/adv/adv_otherdis?adv_date=07032026&advn=83) |
| July 12, 16:00–24:00 | 751,293 | 526 | 4 | [FAA thunderstorm ground stop](https://www.fly.faa.gov/adv/adv_otherdis?adv_date=07122026&advn=71) |
| July 24, 16:00–00:45 next day | 797,221 | 544 | 3 | [FAA airborne-holding advisory](https://www.fly.faa.gov/adv/adv_otherdis?adv_date=07242026&advn=70) |
| October 10, 08:00–19:00 | 455,173 | 523 | 0 | [FAA airborne-holding advisory](https://www.fly.faa.gov/adv/adv_otherdis?adv_date=10102026&advn=15) |

The initial 150 km July 3 analysis returned two candidates. Several July 13 loops
lie beyond 150 km, with the farthest event center about 195 km from ATL. The
August 28 transfer terminated with an incomplete HTTP chunk, so its partial
response was excluded. [August 28 FAA advisory](https://www.fly.faa.gov/adv/adv_otherdis?adv_date=08282026&advn=112)

## Interpretation and limitations

- Receiver coverage and sampling vary. The arrival screen can miss aircraft
  that diverted, landed after the time window, or lacked a visible ATL approach.
  Holds outside the geographic or altitude envelope are outside the study.
- Callsign is blank on 503,978 extracted rows. Labels use the most frequent
  nonblank value per arrival. Vertical rate is zero or null in 66,396 rows,
  reported track in 3,338, reported ground speed in 1,064 and true heading in
  665,493. Zero can represent a real measurement or a source default.
  Diagnostic course and speed use positional differences. Altitude uses the
  broadcast barometric field in feet.
- The geometry and weather context support suspected holding. ADS-B contains
  no individual ATC clearances. Vectoring or missed approaches can produce
  similar tracks, and detector confidence has no probabilistic calibration
  or measured recall.
- Distance is the path flown during the estimated interval. Excess mileage
  would require a defensible counterfactual route. Event durations and circuit
  estimates depend on the entry and exit boundaries.

## Review decision

The feasibility review approved July 13 and the 17:50–19:45 UTC replay window.
The final replay highlights the eleven visually convincing events. DAL131
appears with ordinary arrivals. [Replay and exports](README.md#replay-and-exports)

## Audit of unhighlighted loops

A sensitivity check used the same recorded replay arrival trajectories and
excluded intervals overlapping baseline events. Extending the maximum
single-circuit duration from 540 to 630 seconds returned 32 additional
candidate intervals. Relaxing altitude conditions alone returned four. A
broader test also relaxed duration, course rotation, direction consistency,
and return distance and returned 50. These are screening results from
separate tests and can refer to the same observed aircraft movements.

| Track | Visual review |
| --- | --- |
| [DAL664](diagnostics/audit-dal664.png) | The southeast racetrack is a credible missed candidate. A 9.4-minute circuit returns within 2.1 km with just 25 ft of recorded altitude variation. |
| [DAL3182](diagnostics/audit-dal3182.png) | The eastern racetrack is another credible missed candidate. It took 9.8 minutes, returned within 1.6 km and stayed at about 18,000 ft. |
| [SKW4097](diagnostics/audit-skw4097.png) | A racetrack-like turn that lost about 4,000 ft during the flagged span. The descent weakens the near-level holding interpretation. |
| [SWA3359](diagnostics/audit-swa3359.png) | A low-altitude loop near the runways, with a dip and climb before final descent. A longer duration and lower altitude floor expose it, but the path is also consistent with spacing vectors or other terminal maneuvering. |
| [DAL131](diagnostics/event-14-ab8862.png) | Detected at baseline and excluded from prominent highlighting after manual review of its descent entry. |

The longer circuit test demonstrates that the nine-minute cap misses plausible
holding, especially in the eastern and southeastern corridors. The published
highlight set remains the eleven individually reviewed baseline events. The
other sensitivity hits require individual review before they could support a
larger highlight set or a revised count. The faint layer includes these tracks
and other likely arrivals. The bright layer is a reviewed selection rather
than a census of all airborne holding.

Reproduce the sensitivity checks with
`python maps/day27-new-tool/audit_loops.py data/raw/day27/20260713T160000-20260714T000000-250km-r250`.
The complete sensitivity table is cached locally in the analysis directory.
