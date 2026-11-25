# Day 24 · Network — The Geometry of Glory

**Every Pass. One Final. A Lifetime of Waiting.**

How did Lionel Messi move the ball in the match that made him a World Cup champion?
The Golden Web traces his passing and shooting decisions on one pitch as the
December 18, 2022 final unfolds. Argentina drew France 3–3 after extra time and
won 4–2 on penalties. [FIFA match retrospective](https://www.fifa.com/en/tournaments/mens/worldcup/articles/argentina-france-2022-final-greatest-games)

[4K poster](poster.png) · [Cinematic video](the-geometry-of-glory.mp4) · [Validation report](data/validation.json)

## Run and reproduce

From the repository root:

```sh
python3 -m pip install pandas numpy
python3 maps/day24-network/prepare_data.py
python3 scripts/preview_map.py --directory maps/day24-network --port 8024
```

Open `http://127.0.0.1:8024/map.html`. Use **Play**, **Replay**, the timeline
and the speed selector to navigate the film. The scrubber is scaled in played match time,
including added time, with a separate shootout segment. Use the wheel or pinch to zoom, or focus the pitch and press plus or minus. **Reset view** restores the fixed composition. Hover a pass to see its
recipient, minute, length, outcome and progressive status. Reduced-motion
preferences open the completed view. A static poster covers feed and WebGL
failures.

The pipeline writes `data/raw/day24-network/validated-passes.json` with the
event-level passes, shots and score events. `data/raw/day24-network/web.json`
contains local reference coordinates for the passes.
`maps/day24-network/data/validation.json` contains public QA, aggregate
counts and scoreboard checkpoints. Use `--refresh` to re-fetch the pinned
snapshot. Fetch and validation failures exit with an error.

The Pages build ships the aggregate report, locally bundled Three.js r180
and OrbitControls, Playfair Display, Bodoni Moda and Manrope fonts, the poster and the video. The browser
loads the single pinned final event file directly from StatsBomb and verifies
its totals against the build report. No API key is needed. The raw cache and
event-level extracts are excluded from Git and the Pages build under
[StatsBomb’s Public Data User Agreement](https://github.com/hudl/open-data/blob/master/LICENSE.pdf).
The poster, page and film credit StatsBomb with
[Hudl’s official StatsBomb mark](https://static.hudl.com/craft/productAssets/statsbomb_icon.svg).

## Match scope and validation

The pipeline resolves the men’s 2022 FIFA World Cup (competition **43**,
season **106**) from the competition catalog, then selects the Argentina–France
final by stage, fixture and date. It identifies Messi by the full name
**Lionel Andrés Messi Cuccittini** and the Argentina team ID. Pass totals
include periods 1–4 and all recorded restart types. Period 5 is separate.
All six goals by either team update the score, and all eight shootout
attempts update the penalties sequence. Only Messi’s passes and shots leave
geometry in the main view. His shootout goal is a closing streak that fades
away. [Pinned StatsBomb Open Data source](https://github.com/hudl/open-data/tree/4b73468fc5b0f1950f9f66fada70ad3a4f9327cb)

| Measure | Final |
| --- | ---: |
| Pass attempts | 60 |
| Completed | 49 |
| Completion | 81.7% |
| Progressive | 14 |
| Shot assists | 2 |
| Goal assists | 0 |
| Match shots | 5 |
| Match goals | 2 |

A missing `pass.outcome` counts as completion. The extraction cross-checks
linked ball-receipt outcomes where available. A **progressive pass** is a
completed pass that reduces Euclidean distance to the centre of the attacking
goal by **at least 10 modeled metres** on a standardized 105 × 68 m pitch.
The threshold measures approach to the goal centre and can include a diagonal
pass. A shorter forward pass can fall below the threshold.
[StatsBomb Open Data specification](https://github.com/hudl/open-data/tree/master/doc)

The recipient ranking counts completed passes by StatsBomb player ID.
Ties use the earliest completed receipt in the match. Di María, Álvarez
and Molina each received five completed passes. Di María and Álvarez reach
the top five on the tie-break.

## Geometry and timing

Attack is standardized toward StatsBomb `x = 120`. Argentina’s median shot
origin lies beyond `x = 90` in every playing period. The scene maps
`X = (x − 60) × 105/120` and `Z = (y − 40) × 68/80`, so the attacking
goal is at `(52.5, 0)` and the direction arrow points along positive X.
Both axes of every plotted endpoint are checked for finite, in-bounds
values. The source’s third shot-end coordinate is preserved in the JSON.
The drawing uses the horizontal position. The poster leaders start at each recorded goal endpoint. On the StatsBomb grid, those endpoints are (120, 41.8) for the penalty and (120, 40.9) for the extra-time goal. A vertical orthographic camera
keeps the touchlines horizontal and Argentina attacks from left to right.

Each connection represents the recorded origin and destination of an
individual event. All streaks lie on the pitch with the same small
vertical offset to prevent z-fighting. A GPU ribbon shader draws the bright
head, feathered tail and dimmer permanent trail. One points batch supplies
origin lights and destination pulses. Display priority is **goal**, **other
shot**, **shot or goal assist**, **other progressive completion**, **other
completion**, **unsuccessful pass**. Progressive assists still count
as progressive for the statistics if they meet the distance rule.

Playback sorts by period, timestamp and event index. Gaps are compressed
with a bounded square-root function of elapsed match time. Streaks last
roughly 0.4–0.7 seconds, with an approximately two-second emphasis for
Messi’s goals. The clock shows the source time at the latest displayed
event, with separate stoppage, extra-time and shootout labels. Score changes
tied to Messi’s shots occur on arrival. The two announcements use football
minute notation, so 22:24 appears as **23′**. Streak travel time and speed
are illustrative. The interactive replay holds its final frame for six seconds.

## Poster and video export

With the preview server running:

```sh
npm install --prefix /tmp/day24-tools playwright@1.56.1
/tmp/day24-tools/node_modules/.bin/playwright install chromium
NODE_PATH=/tmp/day24-tools/node_modules node maps/day24-network/export_poster.cjs
NODE_PATH=/tmp/day24-tools/node_modules node maps/day24-network/export_video.cjs
```

The PNG is 3840 × 2160 and uses the completed scene. The MP4 is a silent
1920 × 1080 H.264 social cut at 30 fps. Its 15-second edit slows
the scoring streaks relative to surrounding play and holds the final score for nearly three seconds. Both
files are ready to upload to LinkedIn. Set `DAY24_WIDTH`, `DAY24_HEIGHT`
and `DAY24_FPS` to override the video capture settings, or `DAY24_CHROME`
to select an installed browser. Exporters use the local event file when its
SHA-256 matches the validation report. The video script renders frame `n` at
`n / fps` through the same timeline and pipes the frames to FFmpeg.

Run `python3 scripts/build_pages.py` to package the map at `day24-network/`.
