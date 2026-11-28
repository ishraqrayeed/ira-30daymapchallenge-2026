"""Render the Day 28 map and mux a continuous source excerpt with FFmpeg."""
import argparse
import json
import math
import os
from pathlib import Path
import random
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont

DAY = Path(__file__).resolve().parent
SIZE = (1920, 1080)
FPS = 30
SECONDS = 30
AUDIO_START = 212.8
PEAK_TIME = 23
HALO_RADIUS_SCALE = 1.20 * 1.30
HALO_INTENSITY = 1.30 * (48 / 255) * 1.70
HALO_EXTENT = 37
PHASE_STEPS = 48
SERIF = "/System/Library/Fonts/Supplemental/Baskerville.ttc"
SANS = "/System/Library/Fonts/Supplemental/Arial.ttf"
ITALIC = "/System/Library/Fonts/Supplemental/Georgia Italic.ttf"
# Annotation positions are lon/lat with small cartographic offsets where needed.
LABELS = [
    ("Uttara", 90.393, 23.872, 0), ("Mirpur", 90.359, 23.814, 0),
    ("Gulshan", 90.414, 23.800, 0), ("Badda", 90.448, 23.784, 0),
    ("Mohammadpur", 90.354, 23.767, 0), ("Dhanmondi", 90.383, 23.746, 0),
    ("Motijheel", 90.433, 23.735, 0), ("Old Dhaka", 90.404, 23.712, 0),
    ("Jatrabari", 90.447, 23.709, 0),
]


def font(path, size):
    return ImageFont.truetype(path, size)


class Map:
    def __init__(self):
        from pyproj import Transformer
        self.project = Transformer.from_crs(4326, 32646, always_xy=True).transform
        self.data = json.loads((DAY / "map-data.json").read_text())
        coords = np.array([coordinate for polygon in self.data["boundary"]
                           for ring in polygon for coordinate in ring])
        low, high = coords.min(axis=0), coords.max(axis=0)
        self.origin = (low + high) / 2
        self.scale = 915 / (high[1] - low[1])
        self.outline = [[self.points(ring) for ring in polygon] for polygon in self.data["boundary"]]
        self.background = self.make_background()
        self.ink = self.make_ink()
        self.sites = self.make_sites()
        self.halos = self.make_halos()
        axis = (np.arange(40) + .5) / 8 - 2.5
        disk = np.hypot(axis[:, None], axis) <= 1.8
        coverage = disk.reshape(5, 8, 5, 8).mean(axis=(1, 3))
        self.center_masks = [
            Image.fromarray(np.rint(coverage * opacity).astype(np.uint8))
            for opacity in range(256)
        ]
        self.light_box = (
            min(site[0] for site in self.sites) - HALO_EXTENT,
            min(site[1] for site in self.sites) - HALO_EXTENT,
            max(site[0] for site in self.sites) + HALO_EXTENT + 1,
            max(site[1] for site in self.sites) + HALO_EXTENT + 1,
        )

    def point(self, x, y):
        return (1257 + (x - self.origin[0]) * self.scale,
                536 - (y - self.origin[1]) * self.scale)

    def points(self, coordinates):
        return [self.point(x, y) for x, y in coordinates]

    def make_background(self):
        x, y = np.meshgrid(np.arange(SIZE[0]), np.arange(SIZE[1]))
        twilight = np.exp(-(((x - 1215) / 950) ** 2 + ((y - 420) / 750) ** 2))
        city = Image.new("L", SIZE)
        mask = ImageDraw.Draw(city)
        for shell, *holes in self.outline:
            mask.polygon(shell, fill=255)
            for hole in holes:
                mask.polygon(hole, fill=0)
        base = np.array([12, 15, 33]) + twilight[..., None] * [8, 10, 20]
        base += (np.asarray(city) / 255)[..., None] * [3, 5, 8]
        background = Image.fromarray(np.uint8(base)).convert("RGBA")
        streets = Image.new("L", SIZE)
        street_ink = ImageDraw.Draw(streets)
        for line in self.data["streets"]:
            street_ink.line(self.points(line), fill=255, width=1)
        # Keep about one third of the neighborhood street contrast outside the city.
        street_opacity = (np.asarray(streets) > 0) * (85 + np.asarray(city, dtype=np.uint16) * 170 // 255)
        background.paste("#222b45", mask=Image.fromarray(street_opacity.astype(np.uint8)))
        draw = ImageDraw.Draw(background)
        for key, color, width in [
            ("arteries", "#303b59", 1), ("channels", "#32496b", 2),
        ]:
            for line in self.data[key]:
                draw.line(self.points(line), fill=color, width=width)
        water = Image.new("L", SIZE)
        draw_water = ImageDraw.Draw(water)
        for shell, *holes in self.data["water"]:
            draw_water.polygon(self.points(shell), fill=255)
            for hole in holes:
                draw_water.polygon(self.points(hole), fill=0)
        background.paste("#2b4266", mask=water)
        shade = Image.new("RGBA", SIZE, (12, 15, 33, 0))
        alpha = 1 - np.clip((x - 475) / 440, 0, 1)
        right = np.clip((x - 1640) / 280, 0, 1) * .65
        edge = np.clip((85 - y) / 85, 0, 1) * .40 + np.clip((y - 975) / 105, 0, 1) * .53
        shade.putalpha(Image.fromarray(np.uint8(255 * np.maximum.reduce([alpha, right, edge]))))
        return Image.alpha_composite(background, shade)

    def make_ink(self):
        # Supersample the fixed linework, lettering and fine rules.
        layer = Image.new("RGBA", (SIZE[0] * 2, SIZE[1] * 2))
        draw = ImageDraw.Draw(layer)
        for polygon in self.outline:
            for ring in polygon:
                draw.line([(2*x, 2*y) for x, y in ring], fill=(137, 155, 182, 205), width=3)

        def label(name, lng, lat, angle):
            x, y = self.point(*self.project(lng, lat))
            patch = Image.new("RGBA", (430, 82))
            ImageDraw.Draw(patch).text(
                (215, 40), name, anchor="mm", font=font(SANS, 42),
                fill="#e7e7f0", stroke_width=5, stroke_fill="#101427",
            )
            patch = patch.rotate(angle, Image.Resampling.BICUBIC, expand=True)
            layer.alpha_composite(patch, (round(2*x - patch.width/2), round(2*y - patch.height/2)))

        for annotation in LABELS:
            label(*annotation)

        def words(x, y, content, face, size, fill):
            draw.text((2*x, 2*y), content, font=font(face, size*2), fill=fill, anchor="lt")

        words(105, 335, "30DAYMAPCHALLENGE 2026   /   DAY 28 · FEELING", SANS, 17, "#aab9d2")
        words(100, 383, "City of", SERIF, 106, "#f0edf1")
        words(100, 476, "Mosques", SERIF, 126, "#f9d7a0")
        words(107, 615, "Dhaka at the evening call to prayer", ITALIC, 27, "#dedcee")
        words(107, 1008, "© OpenStreetMap contributors  ·  City boundary: BBS / OCHA", SANS, 16, "#aab9d2")
        return layer.resize(SIZE, Image.Resampling.LANCZOS)

    def make_sites(self):
        rng = random.Random(28)
        groups = {}
        for _, x, y in self.data["mosques"]:
            px, py = self.point(x, y)
            groups.setdefault((int(px / 52), int(py / 52)), []).append((round(px), round(py)))
        keys = sorted(groups)
        first = [groups[key].pop(rng.randrange(len(groups[key])))
                 for key in rng.sample(keys, min(14, len(keys)))]
        sites = [(point, rng.uniform(.05, 2.4)) for point in first]
        batches = []
        for group in groups.values():
            rng.shuffle(group)
            for offset in range(0, len(group), 5):
                batches.append(group[offset:offset+5])
        rng.shuffle(batches)
        for i, batch in enumerate(batches):
            onset = 4 + 16.8 * i / max(1, len(batches)-1)
            sites.extend((point, onset + rng.uniform(0, .42)) for point in batch)
        return [(x, y, start, rng.uniform(0, math.tau), rng.uniform(.75, 1.42), rng.uniform(13, 19))
                for (x, y), start in sites]

    @staticmethod
    def make_halos():
        axis = np.arange(-HALO_EXTENT, HALO_EXTENT + 1)
        x, y = np.meshgrid(axis, axis)
        distance, angle = np.hypot(x, y), np.arctan2(y, x)
        halos = {}
        for phase_index in range(PHASE_STEPS):
            phase = phase_index * math.tau / PHASE_STEPS
            # The broad swell travels around a fixed center. Smaller lobes soften its contour.
            edge = 1 + .14 * np.cos(angle - phase) + .06 * np.cos(3 * angle + phase)
            for radius_step in range(round(2 * 13 * HALO_RADIUS_SCALE),
                                     round(2 * 19 * HALO_RADIUS_SCALE) + 1):
                radius = radius_step / 2
                profile = np.clip(1 - (distance / (radius * edge)) ** 1.2, 0, 1) ** 3
                halos[radius_step, phase_index] = (profile * HALO_INTENSITY).astype(np.float32)
        return halos

    def frame(self, seconds):
        image = self.background.copy()
        left, top, right, bottom = self.light_box
        light = np.zeros((bottom-top, right-left), dtype=np.float32)
        inner_light = np.zeros_like(light)
        active = []
        # Let the last arrivals mark the brightest moment, then settle gently into the hold.
        settle = min(max((seconds - PEAK_TIME) / 4, 0), 1)
        strength = 1 - .07 * settle**2 * (3 - 2*settle)
        extent = HALO_EXTENT
        for x, y, start, phase, speed, radius in self.sites:
            elapsed = min(max((seconds-start) / 1.7, 0), 1)
            if elapsed == 0:
                continue
            mix = elapsed * elapsed * (3 - 2*elapsed)
            phase_step = (seconds * speed * .85 + phase) * PHASE_STEPS / math.tau
            index = int(phase_step)
            blend = phase_step - index
            radius_step = round(2 * HALO_RADIUS_SCALE * radius)
            first = self.halos[radius_step, index % PHASE_STEPS]
            second = self.halos[radius_step, (index+1) % PHASE_STEPS]
            cx, cy = x-left, y-top
            bounds = np.s_[cy-extent:cy+extent+1, cx-extent:cx+extent+1]
            halo = (first * (1-blend) + second * blend) * (mix * strength)
            light[bounds] += halo
            np.maximum(inner_light[bounds], halo, out=inner_light[bounds])
            active.append((x, y, mix))
        # Keep the strongest nearby light and let its neighbors add a bounded wash.
        light = inner_light - .21 * np.expm1(-(light-inner_light) / .29)
        knee, headroom = .42, .10
        light = np.minimum(light, knee) - headroom * np.expm1(-np.maximum(light-knee, 0) / headroom)
        # Make the nearest glow golden while overlapping outer falloff stays amber.
        gold = (inner_light / HALO_INTENSITY) ** 1.4
        rgba = np.stack((243 + 9*gold, 146 + 36*gold, 63 + 19*gold, 255*light), axis=-1)
        overlay = Image.fromarray(np.rint(rgba).astype(np.uint8))
        image.alpha_composite(overlay, (left, top))
        for x, y, mix in active:
            image.paste((249, 194, 114, 255), (x-2, y-2, x+3, y+3),
                        self.center_masks[round(255 * mix)])
        return Image.alpha_composite(image, self.ink).convert("RGB")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path, help="Freesound source WAV or its full-length preview")
    parser.add_argument("--review-dir", type=Path)
    parser.add_argument("--poster", type=Path, help="Export the fully lit map as a PNG")
    parser.add_argument("--frames-only", action="store_true")
    args = parser.parse_args()
    map_ = Map()
    if args.poster:
        args.poster.parent.mkdir(parents=True, exist_ok=True)
        map_.frame(PEAK_TIME).save(args.poster)
    if args.review_dir:
        args.review_dir.mkdir(parents=True, exist_ok=True)
        for index in (0, 450, PEAK_TIME * FPS, 899):
            map_.frame(index / FPS).save(args.review_dir / f"frame-{index}.png")
    if args.frames_only:
        return
    output = DAY / "output/city-of-mosques.mp4"
    output.parent.mkdir(exist_ok=True)
    temp = output.with_suffix(".partial.mp4")
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "warning", "-y",
        "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", "1920x1080",
        "-framerate", str(FPS), "-i", "pipe:0", "-ss", str(AUDIO_START), "-i", str(args.recording),
        "-map", "0:v:0", "-map", "1:a:0", "-t", str(SECONDS), "-c:v", "libx264", "-preset", "fast",
        "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k",
        "-movflags", "+faststart", str(temp),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        try:
            for index in range(FPS * SECONDS):
                encoder.stdin.write(map_.frame(index / FPS).tobytes())
                if index % 150 == 0:
                    print(f"Rendered {index / FPS:g} s", flush=True)
        finally:
            encoder.stdin.close()
        if encoder.wait():
            raise SystemExit("FFmpeg export failed")
    os.replace(temp, output)


if __name__ == "__main__":
    main()
