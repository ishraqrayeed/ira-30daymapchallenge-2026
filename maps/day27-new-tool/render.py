"""Render the approved Day 27 historical replay and its closing poster."""

import argparse
from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
from matplotlib import font_manager
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
from pyproj import Transformer
from shapely.geometry import LineString, Point

from analyze import CRS, read_runways

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STATES = ROOT / "maps/day13-interactions/data/states.geojson"
FONTS = HERE / "fonts"
START = pd.Timestamp("2026-07-13T17:50:00")
END = pd.Timestamp("2026-07-13T19:45:00")
EDT = ZoneInfo("America/New_York")
BACKGROUND = "#0C2340"
GRID = "#254766"
ARRIVAL = "#52799B"
HOLD = "#9DBDD5"
IVORY = "#EAF4FC"
SIZE = (3840, 2160)
MAP_CENTER = np.array([2670, 1080])
MAP_SCALE = 0.00428
RADIUS = 250_000
FPS = 30
LEAD = 0.8
REPLAY = 23
LENGTH = 28
NORMAL_WIDTH = 3
NORMAL_OPACITY = 124
HOLD_WIDTH = 7
MAX_GAP = 35
AIRCRAFT = np.array(
    [
        [0, 12],
        [2, 9],
        [3, 3],
        [11, -2],
        [11, -4],
        [3, -2],
        [2, -7],
        [5, -9],
        [5, -10],
        [0, -9],
        [-5, -10],
        [-5, -9],
        [-2, -7],
        [-3, -2],
        [-11, -4],
        [-11, -2],
        [-3, 3],
        [-2, 9],
    ]
)
CALLOUTS = {
    ("DAL1704", "18:33"): ((-237000, 15000), (-96000, 77000), "2.5 EST. CIRCUITS"),
    ("DAL2908", "18:56"): ((-231000, 200000), (-128000, 145000), None),
    ("DAL1384", "18:12"): ((150000, 208000), (109000, 165000), None),
    ("DAL8772", "18:32"): ((1500, -155000), (-84000, -90500), None),
}


def pixel(xy):
    return np.asarray(xy) * np.array([MAP_SCALE, -MAP_SCALE]) + MAP_CENTER


def rgb(hex_code):
    return tuple(bytes.fromhex(hex_code[1:]))


def fade(color, opacity):
    return tuple(
        round(a + (b - a) * opacity) for a, b in zip(rgb(BACKGROUND), rgb(color))
    )


@dataclass
class Track:
    time: np.ndarray
    xy: np.ndarray
    cursor: int = 0


def crop(time, xy, lo, hi):
    """Insert a boundary point only when it falls in a continuous observed span."""
    left, right = np.searchsorted(time, [lo, hi], side="left")
    if right == 0 or left == len(time):
        return None
    if right < len(time) and time[right] == hi:
        right += 1
    t = time[left:right]
    points = xy[left:right]
    if left > 0 and time[left] > lo:
        mix = (lo - time[left - 1]) / (time[left] - time[left - 1])
        points = np.vstack((xy[left - 1] + mix * (xy[left] - xy[left - 1]), points))
        t = np.r_[lo, t]
    if right < len(time) and time[right - 1] < hi:
        mix = (hi - time[right - 1]) / (time[right] - time[right - 1])
        points = np.vstack((points, xy[right - 1] + mix * (xy[right] - xy[right - 1])))
        t = np.r_[t, hi]
    return Track(t, pixel(points)) if len(t) > 1 else None


def get_tracks(analysis):
    arrivals = pd.read_parquet(analysis / "arrivals.parquet")
    events = pd.read_csv(analysis / "events.csv")
    for column in ("start_utc", "end_utc"):
        events[column] = pd.to_datetime(events[column], format="mixed")
    reviewed = events.loc[
        events.start_utc.ge(START)
        & events.end_utc.le(END)
        & events.callsign.ne("DAL131")
    ]
    ordinary, highlights = [], {}
    for flight_id, flight in arrivals.groupby("flight_id", sort=False):
        flight = flight.sort_values("utc")
        seconds = (flight.utc - START).dt.total_seconds().to_numpy()
        xy = flight[["x", "y"]].to_numpy()
        for block in np.split(
            np.arange(len(seconds)), np.flatnonzero(np.diff(seconds) > MAX_GAP) + 1
        ):
            if len(block) < 2:
                continue
            track = crop(seconds[block], xy[block], 0, (END - START).total_seconds())
            if track is None:
                continue
            ordinary.append(track)
            for event in reviewed.loc[reviewed.flight_id.eq(flight_id)].itertuples():
                lo, hi = [
                    (stamp - START).total_seconds()
                    for stamp in (event.start_utc, event.end_utc)
                ]
                hold = crop(seconds[block], xy[block], lo, hi)
                if hold is not None:
                    highlights[(event.callsign, event.start_utc.strftime("%H:%M"))] = (
                        hold
                    )
    if len(reviewed) != 11 or len(highlights) != 11:
        raise ValueError(
            "Expected eleven complete reviewed holding intervals in the replay window"
        )
    flight_count = arrivals.loc[arrivals.utc.between(START, END), "flight_id"].nunique()
    return ordinary, highlights, reviewed, flight_count


def polygon_boundaries():
    states = gpd.read_file(STATES)
    southeast = states.loc[
        states.STUSPS.isin(("AL", "GA", "NC", "SC", "TN", "FL"))
    ].to_crs(CRS)
    return (
        southeast.geometry.boundary.union_all()
        if hasattr(southeast.geometry, "union_all")
        else southeast.geometry.boundary.unary_union
    )


def geometry_lines(geometry):
    if isinstance(geometry, LineString):
        yield list(map(tuple, pixel(geometry.coords)))
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from geometry_lines(part)


@lru_cache(maxsize=None)
def font(size, family="mono"):
    if family == "condensed":
        path = FONTS / "barlow-condensed-bold.ttf"
    elif family == "body":
        path = FONTS / "barlow-regular.ttf"
    else:
        path = Path(
            font_manager.findfont("DejaVu Sans Mono", fallback_to_default=False)
        )
    return ImageFont.truetype(str(path), size)


def text(draw, point, label, size, color=IVORY, family="mono", anchor=None):
    draw.text(point, label, font=font(size, family), fill=color, anchor=anchor)


def geography():
    # Supersample static map linework, keeping single-frame rendering inexpensive.
    scale = 2
    image = Image.new("RGB", tuple(v * scale for v in SIZE), BACKGROUND)
    draw = ImageDraw.Draw(image)

    def line(points, color, width=1):
        draw.line(
            [(round(x * scale), round(y * scale)) for x, y in points],
            fill=color,
            width=round(width * scale),
            joint="curve",
        )

    circle = Point(0, 0).buffer(RADIUS, quad_segs=192)
    project = Transformer.from_crs(4326, CRS, always_xy=True)
    for axis, ticks in enumerate((range(-87, -81), range(32, 36))):
        for tick in ticks:
            varied = (
                np.linspace(30, 38, 150) if axis == 0 else np.linspace(-90, -79, 170)
            )
            fixed = np.full_like(varied, tick)
            lon, lat = (fixed, varied) if axis == 0 else (varied, fixed)
            geoline = LineString(
                np.column_stack(project.transform(lon, lat))
            ).intersection(circle)
            for points in geometry_lines(geoline):
                line(points, fade(GRID, 0.52), 1)
                x, y = points[0] if axis == 0 else points[-1]
                label = f"{abs(tick)}°W" if axis == 0 else f"{tick}°N"
                offset_x, offset_y = (
                    (0, -27 if y > 2100 else 27) if axis == 0 else (36, 0)
                )
                text(
                    draw,
                    ((x + offset_x) * scale, (y + offset_y) * scale),
                    label,
                    23 * scale,
                    fade(HOLD, 0.62),
                    anchor="mm",
                )
    for points in geometry_lines(polygon_boundaries().intersection(circle)):
        line(points, GRID, 2)
    for points in geometry_lines(circle.boundary):
        line(points, fade(GRID, 0.83), 1.6)
    for bearing in range(0, 360, 5):
        angle = np.deg2rad(bearing)
        offset = np.array([np.sin(angle), np.cos(angle)])
        inner = RADIUS - (3500 if bearing % 30 == 0 else 1650)
        line(pixel(np.outer([inner, RADIUS], offset)), fade(GRID, 0.92), 1.15)
    for label, lon, lat in [
        ("TENNESSEE", -85.2, 35.58),
        ("NORTH CAROLINA", -83.65, 35.68),
        ("SOUTH CAROLINA", -82.57, 34.46),
        ("GEORGIA", -83.1, 32.72),
        ("ALABAMA", -86.05, 32.57),
    ]:
        x, y = pixel(project.transform(lon, lat))
        text(
            draw,
            (x * scale, y * scale),
            label,
            29 * scale,
            fade(HOLD, 0.56),
            anchor="mm",
        )
    return image.resize(SIZE, Image.Resampling.LANCZOS)


def layout(runways, flight_count, events):
    layer = Image.new("RGBA", SIZE)
    draw = ImageDraw.Draw(layer)
    x = 145
    draw.line((x, 185, x + 70, 185), fill=HOLD, width=4)
    text(
        draw,
        (x + 93, 187),
        "30DayMapChallenge 2026  ·  Day 27  ·  New Tool",
        28,
        HOLD,
        anchor="lm",
    )
    for y, label in [(269, "WHY PLANES FLY"), (447, "IN CIRCLES")]:
        text(draw, (x - 5, y), label, 175, family="condensed", anchor="lt")
    text(
        draw,
        (x, 680),
        "The invisible waiting rooms above Atlanta",
        65,
        family="body",
        anchor="lt",
    )
    text(
        draw,
        (x, 780),
        "July 13, 2026  ·  1:50–3:45 PM EDT",
        44,
        fade(IVORY, 0.85),
        anchor="lt",
    )
    for y, line in [
        (894, "Thunderstorms disrupted arrivals at Atlanta, and"),
        (952, "aircraft were observed circling in suspected airborne"),
        (1010, "holding patterns."),
    ]:
        text(draw, (x, y), line, 47, fade(IVORY, 0.82), family="body", anchor="lt")
    draw.line((x, 1116, 1430, 1116), fill=GRID, width=2)
    stats = (
        (x, str(flight_count), "LIKELY ATL ARRIVALS"),
        (565, str(len(events)), "HIGHLIGHTED HOLDS"),
        (967, f"{events.duration_s.max()/60:.1f} MIN", "LONGEST HIGHLIGHTED\nHOLD"),
    )
    for left, value, label in stats:
        text(draw, (left, 1164), value, 91, family="condensed", anchor="lt")
        for row, line in enumerate(label.splitlines()):
            text(
                draw, (left, 1283 + 38 * row), line, 31, fade(IVORY, 0.82), anchor="lt"
            )
    for y, color, width, label in [
        (1452, ARRIVAL, NORMAL_WIDTH, "Likely ATL arrivals"),
        (1529, HOLD, HOLD_WIDTH, "Suspected holding patterns"),
    ]:
        draw.line((x, y, x + 63, y), fill=color, width=width)
        text(draw, (x + 91, y), label, 44, color=IVORY, family="body", anchor="lm")
    text(
        draw, (x, 1728), "TRAJECTORY ANALYSIS WITH", 30, fade(IVORY, 0.82), anchor="lt"
    )
    text(draw, (x, 1781), "MovingPandas", 72, family="condensed", anchor="lt")
    draw.line((x, 1954, 1380, 1954), fill=GRID, width=2)
    text(
        draw,
        (x, 2005),
        "ADS-B: ADSB.LOL VIA ADSB.EXPOSED  ·  ODbL 1.0",
        25,
        fade(IVORY, 0.77),
        anchor="lt",
    )
    text(
        draw,
        (x, 2051),
        "RUNWAYS: OURAIRPORTS  ·  BOUNDARIES: U.S. CENSUS",
        25,
        fade(IVORY, 0.77),
        anchor="lt",
    )
    mx, my = MAP_CENTER
    for runway in runways:
        coordinates = list(map(tuple, pixel(runway.coords)))
        draw.line(coordinates, fill=BACKGROUND, width=6)
    for runway in runways:
        draw.line(list(map(tuple, pixel(runway.coords))), fill=IVORY, width=2)
    draw.line(
        (mx + 19, my + 11, mx + 77, my + 40, mx + 118, my + 40), fill=HOLD, width=2
    )
    draw.text(
        (mx + 129, my + 40),
        "ATL",
        font=font(61, "condensed"),
        fill=IVORY,
        stroke_width=3,
        stroke_fill=BACKGROUND,
        anchor="lm",
    )
    x0, y0 = 3434, 2041
    length = 50_000 * MAP_SCALE
    draw.line((x0, y0, x0 + length, y0), fill=HOLD, width=2)
    for tick in (x0, x0 + length / 2, x0 + length):
        draw.line((tick, y0 - 9, tick, y0 + 9), fill=HOLD, width=3)
    text(draw, (x0 + length / 2, y0 + 17), "50 KM", 25, fade(IVORY, 0.84), anchor="mt")
    return layer


def create_callouts(events, highlights):
    result = []
    for event in events.itertuples():
        key = (event.callsign, event.start_utc.strftime("%H:%M"))
        if key not in CALLOUTS:
            continue
        destination, target, detail = CALLOUTS[key]
        x, y = pixel(destination)
        path = highlights[key].xy
        nearest = np.linalg.norm(path - pixel(target), axis=1).argmin()
        tx, ty = path[nearest]
        result.append(
            (
                (event.end_utc - START).total_seconds(),
                x,
                y,
                tx,
                ty,
                event.callsign,
                f"{event.duration_s/60:.1f} MIN  /  {round(event.mean_altitude_ft/50)*50:,} FT",
                detail,
            )
        )
    return result


def annotations(draw, callouts, seconds):
    for show, x, y, tx, ty, name, metrics, detail in callouts:
        if seconds < show:
            continue
        right = x > tx
        anchor = "lt"
        length = draw.textlength(metrics, font=font(38))
        elbow = x - 13 if right else x + length + 12
        endpoint = x if right else x + length
        leader = [(tx, ty)]
        if not right and ty > y:
            leader.append((elbow, y + (151 if detail else 111)))
        leader.extend(((elbow, y - 11), (endpoint, y - 11)))
        draw.line(leader, fill=HOLD, width=2)
        draw.ellipse((tx - 4, ty - 4, tx + 4, ty + 4), fill=HOLD)
        draw.line((x, y - 11, x + length, y - 11), fill=HOLD, width=2)
        draw.text(
            (x, y + 3),
            name,
            font=font(58 if detail else 49, "condensed"),
            fill=IVORY,
            stroke_width=3,
            stroke_fill=BACKGROUND,
            anchor=anchor,
        )
        draw.text(
            (x, y + 67),
            metrics,
            font=font(38),
            fill=fade(IVORY, 0.88),
            stroke_width=3,
            stroke_fill=BACKGROUND,
            anchor=anchor,
        )
        if detail:
            text(draw, (x, y + 116), detail, 29, fade(IVORY, 0.81), anchor=anchor)


def clock(draw, seconds):
    stamp = START.to_pydatetime().replace(tzinfo=ZoneInfo("UTC")) + timedelta(
        seconds=seconds
    )
    local = stamp.astimezone(EDT)
    text(
        draw,
        (850, 1740),
        local.strftime("%I:%M:%S %p EDT").lstrip("0"),
        43,
        IVORY,
        anchor="lt",
    )
    text(draw, (850, 1810), "HISTORICAL REPLAY  /  300×", 22, HOLD, anchor="lt")


def advance(tracks, seconds, draw, color, width):
    """Persist finished segments and return the remaining partial segments."""
    partial = []
    for track in tracks:
        t, xy = track.time, track.xy
        if seconds < t[0] or track.cursor >= len(t) - 1:
            continue
        index = int(np.searchsorted(t, seconds, side="right") - 1)
        if index > track.cursor:
            draw.line(
                list(map(tuple, xy[track.cursor : index + 1])),
                fill=color,
                width=width,
                joint="curve",
            )
            track.cursor = index
        if index + 1 < len(t):
            vector = xy[index + 1] - xy[index]
            tail = xy[index] + vector * (
                (seconds - t[index]) / (t[index + 1] - t[index])
            )
            partial.append((xy[index], tail, vector))
    return partial


def silhouette(draw, center, vector):
    length = np.linalg.norm(vector)
    if length == 0:
        return
    forward = vector / length
    right = np.array([-forward[1], forward[0]])
    xy = center + 1.08 * (
        np.outer(AIRCRAFT[:, 0], right) + np.outer(AIRCRAFT[:, 1], forward)
    )
    draw.polygon(list(map(tuple, xy)), fill=IVORY)


def render(analysis, output, poster_only, encoder):
    arrivals, holds, events, flight_count = get_tracks(analysis)
    runways = read_runways()
    base = geography().convert("RGBA")
    furniture = layout(runways, flight_count, events)
    callouts = create_callouts(events, holds)
    end = (END - START).total_seconds()
    # Independent layers keep ordinary marks behind the bright accumulated loops.
    normal = Image.new("RGBA", SIZE)
    highlight = Image.new("RGBA", SIZE)
    normal_draw, hold_draw = ImageDraw.Draw(normal), ImageDraw.Draw(highlight)

    def frame(seconds, markers=True, show_clock=True):
        ordinary = advance(
            arrivals,
            seconds,
            normal_draw,
            (*rgb(ARRIVAL), NORMAL_OPACITY),
            NORMAL_WIDTH,
        )
        holding = advance(
            holds.values(), seconds, hold_draw, (*rgb(HOLD), 249), HOLD_WIDTH
        )
        image = Image.alpha_composite(base, normal)
        draw = ImageDraw.Draw(image)
        for begin, tail, _ in ordinary:
            draw.line(
                (tuple(begin), tuple(tail)),
                fill=fade(ARRIVAL, NORMAL_OPACITY / 255),
                width=NORMAL_WIDTH,
            )
        image.alpha_composite(highlight)
        draw = ImageDraw.Draw(image)
        for begin, tail, _ in holding:
            draw.line((tuple(begin), tuple(tail)), fill=HOLD, width=HOLD_WIDTH)
        image.alpha_composite(furniture)
        draw = ImageDraw.Draw(image)
        annotations(draw, callouts, seconds)
        if markers:
            for _, tail, vector in ordinary:
                silhouette(draw, tail, vector)
        if show_clock:
            clock(draw, seconds)
        return image.convert("RGB")

    output.mkdir(parents=True, exist_ok=True)
    poster = output / "why-planes-fly-in-circles.png"
    if poster_only:
        frame(end, markers=False, show_clock=False).save(poster, optimize=True)
        return
    video = output / "why-planes-fly-in-circles.mp4"
    temporary = video.with_suffix(".part.mp4")
    settings = (
        ["-preset", "veryfast", "-crf", "17"]
        if encoder == "libx264"
        else ["-b:v", "12M"]
    )
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pixel_format",
        "rgb24",
        "-video_size",
        "3840x2160",
        "-framerate",
        str(FPS),
        "-i",
        "-",
        "-an",
        "-c:v",
        encoder,
        *settings,
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(temporary),
    ]
    start_frame = frame(0, markers=False)
    with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
        for index in range(LENGTH * FPS):
            at = index / FPS
            seconds = max(0, min(end, (at - LEAD) * end / REPLAY))
            if at < LEAD:
                blend = min(1, 0.60 + 0.40 * (at / LEAD))
                image = Image.blend(
                    Image.new("RGB", SIZE, BACKGROUND), start_frame, blend
                )
            elif index == round((LEAD + REPLAY) * FPS):
                poster_frame = frame(end, markers=False, show_clock=False)
                poster_frame.save(poster, optimize=True)
                closing = poster_frame.copy()
                clock(ImageDraw.Draw(closing), end)
                image = closing
            elif index < round((LEAD + REPLAY) * FPS):
                image = frame(seconds)
            else:
                image = closing
            process.stdin.write(image.tobytes())
            if index % (FPS * 5) == 0:
                print(f"Rendered {at:.0f} / {LENGTH} s", flush=True)
        process.stdin.close()
        if process.wait():
            raise RuntimeError("FFmpeg encoding failed")
    temporary.replace(video)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path)
    parser.add_argument("--output", type=Path, default=HERE / "output")
    parser.add_argument("--poster-only", action="store_true")
    parser.add_argument(
        "--encoder", choices=("libx264", "h264_videotoolbox"), default="libx264"
    )
    args = parser.parse_args()
    render(args.analysis, args.output, args.poster_only, args.encoder)


if __name__ == "__main__":
    main()
