"""Package the reviewed HTML map for GitHub Pages without source data caches."""

import json
from pathlib import Path
import re
import shutil
import hashlib

ROOT = Path(__file__).resolve().parents[1]

DAY3_FILES = ('poster.html', 'README.md', 'map.qa.json', 'map.results.md',
              'context.qa.json', 'config.json', 'context-config.json',
              'source-manifest.json', 'boundary-source.json',
              'farmgate_15min.geojson', 'farmgate_30min.geojson', 'farmgate_45min.geojson',
              'farmgate_accessibility.geojson', 'farmgate_display_bands.geojson',
              'dhaka_mrt6_stations.csv', 'dhaka_mrt6_stations.geojson',
              'estimated_rail_segments.csv', 'dhaka_city_boundary.geojson',
              'dhaka_city_corporations.geojson', 'dhaka_city_geofence.geojson',
              'dhaka_labels.geojson')


DAY4_FILES = ('README.md', 'map.qa.json', 'map.results.md', 'config.json',
              'source-manifest.json', 'record-review.json', 'visual-review.json', 'day04_audit.json',
              'analysis.json', 'dbscan_parameter_sweep.csv',
              'manhattan_halal_locations.csv', 'manhattan_halal_locations.geojson',
              'manhattan_halal_clusters.geojson', 'manhattan_boundary.geojson',
              'poc.html', 'poc.qa.json')


DAY5_FILES = ('poster.html', 'README.md', 'map.qa.json', 'layout.qa.json',
              'analysis.json', 'source-manifest.json', 'map.results.md')


DAY6_FILES = ('README.md', 'source-manifest.json', 'data-audit.json',
              'survey-review.json', 'label-evidence.json', 'final-polish.qa.json', 'map.qa.json', 'validation.json', 'visual-review.json',
              'web-data.qa.json', 'web.qa.json', 'highres-export.qa.json', 'linkedin-export.qa.json')


DAY6_WEB_FILES = ('web/map-data.json', 'web/style.css', 'web/map-controls.js', 'web/app.js',
                  'web/vendor/leaflet.js', 'web/vendor/leaflet.css', 'web/vendor/LEAFLET-LICENSE.txt')
DAY6_EXPORTS = ('exports/day06_telluride.png', 'exports/day06_telluride_linkedin.png',
                'exports/day06_telluride_3000x3750.png')


DAY13_FILES = ('map.html', 'app.js', 'core.js', 'session.js', 'routing-worker.js', 'style.css',
               'README.md', 'DATA_SOURCES.md', 'qa-review.json', 'routing-tests.json', 'session-tests.json',
               'download_data.py', 'prepare_states.py', 'prepare_graph.py', 'optimize_display.py',
               'prepare_shields.py', 'refresh_turns.py', 'data/states.geojson', 'data/state-labels.json',
               'data/census-source.json', 'data/graph.json.gz', 'data/graph.qa.json',
               'data/highways.geojson.gz', 'data/shields.geojson', 'data/sources.json',
               'vendor/maplibre-gl.js', 'vendor/maplibre-gl.css', 'vendor/MAPLIBRE-LICENSE.txt',
               'vendor/turf.min.js', 'vendor/TURF-LICENSE.txt', 'vendor/barlow-regular.ttf',
               'vendor/barlow-semibold.ttf', 'vendor/barlow-condensed-bold.ttf', 'vendor/BARLOW-OFL.txt')


def package_day13(root: Path, destination: Path) -> None:
    """Package the static game, excluding raw OSM caches and browser test utilities."""
    source = root / 'maps/day13-interactions'
    if not (source / 'map.html').is_file():
        return
    qa = json.loads((source / 'data/graph.qa.json').read_text())
    routing = json.loads((source / 'routing-tests.json').read_text())
    session = json.loads((source / 'session-tests.json').read_text())
    if not qa['passed'] or qa['state_count'] != 48 or not routing['passed'] or not session['passed']:
        raise ValueError('Day 13 graph, routing or budget validation failed')
    if routing['graph_sha256'] != hashlib.sha256((source / 'data/graph.json.gz').read_bytes()).hexdigest():
        raise ValueError('Day 13 routing checks do not match the packaged graph')
    target = destination / 'day13-interactions'
    for name in DAY13_FILES:
        if not (source / name).is_file():
            raise ValueError(f'Day 13 asset missing: {name}')
        relative = Path('index.html' if name == 'map.html' else name)
        if target.is_symlink() or any((target / part).is_symlink()
                                     for part in [relative, *relative.parents]):
            raise ValueError(f'Refusing to overwrite a Day 13 symlink: {name}')
    for name in DAY13_FILES:
        output = target / ('index.html' if name == 'map.html' else name)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
    print('Packaged Day 13 browser-only 1,000-mile road trip')


DAY14_FILES = ('map.html', 'app.js', 'tree-layer.js', 'camera-path.js', 'ground-texture.js', 'vendor/three.module.js', 'vendor/THREE-LICENSE.txt', 'style.css', 'README.md', 'requirements.txt', 'qa-review.json',
               'prepare_data.py', 'extract_osm.py', 'validate_data.py', 'orient_benches.py',
               'data/basemap.json', 'data/parks.geojson', 'data/park-points.geojson',
               'data/boundary.geojson', 'data/interiors.geojson', 'data/qa.json',
               'data/sources.json', 'vendor/maplibre-gl.js', 'vendor/maplibre-gl.css',
               'vendor/MAPLIBRE-LICENSE.txt', 'vendor/maplibre-gl-csp-worker.js')


def package_day19(root: Path, destination: Path) -> None:
    """Package the static poster and its reproduction notes."""
    source = root / 'maps/day19-smell'
    if not (source / 'map.html').is_file():
        return
    target = destination / 'day19-smell'
    files = ('map.html', 'README.md', 'render.py', 'requirements.txt',
             'assets/cinnamon.png', 'exports/where-cinnamon-grows.png',
             'exports/where-cinnamon-grows.pdf')
    for name in files:
        relative = Path('index.html' if name == 'map.html' else name)
        if not (source / name).is_file():
            raise ValueError(f'Day 19 asset missing: {name}')
        if any((target / part).is_symlink() for part in (relative, *relative.parents)):
            raise ValueError(f'Refusing to overwrite a Day 19 symlink: {name}')
    for name in files:
        output = target / ('index.html' if name == 'map.html' else name)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
    print('Packaged Day 19 Kerinci Highlands poster')


def package_day20(root: Path, destination: Path) -> None:
    """Publish the club atlas using only its reviewed browser assets."""
    source = root / 'maps/day20-hexagons/outputs/clubs'
    if not (source / 'map.html').is_file():
        return
    target = destination / 'day20-hexagons'
    files = {'map.html': 'index.html', 'reveal.js': 'reveal.js',
             'national-r3.svg': 'national-r3.svg', 'h3-r3-panel.json': 'h3-r3-panel.json',
             'dribbling-engraving.png': 'dribbling-engraving.png'}
    for name, output in files.items():
        if not (source / name).is_file():
            raise ValueError(f'Day 20 asset missing: {name}')
        if target.is_symlink() or (target / output).is_symlink():
            raise ValueError(f'Refusing to overwrite a Day 20 symlink: {output}')
    target.mkdir(parents=True, exist_ok=True)
    for name, output in files.items():
        shutil.copyfile(source / name, target / output)
    print('Packaged Day 20 interactive soccer club atlas')


def package_day22(root: Path, destination: Path) -> None:
    """Package the projection story and its local geographic assets."""
    source = root / 'day22-projection'
    if not (source / 'map.html').is_file():
        return
    target = destination / 'day22-projection'
    files = ('map.html', 'style.css', 'story.mjs', 'globe.mjs',
             'geography/land.geojson', 'geography/russia.geojson',
             'vendor/d3-array.min.js', 'vendor/d3-array-LICENSE.txt',
             'vendor/d3-geo.min.js', 'vendor/d3-geo-LICENSE.txt',
             'vendor/bricolage.woff2', 'vendor/bricolage-LICENSE.txt',
             'vendor/three.module.js', 'vendor/THREE-LICENSE.txt')
    for name in files:
        relative = Path('index.html' if name == 'map.html' else name)
        if not (source / name).is_file():
            raise ValueError(f'Day 22 asset missing: {name}')
        if any((target / part).is_symlink() for part in (relative, *relative.parents)):
            raise ValueError(f'Refusing to overwrite a Day 22 symlink: {name}')
    for name in files:
        output = target / ('index.html' if name == 'map.html' else name)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
    report = target / 'README.md'
    if report.is_symlink():
        raise ValueError('Refusing to overwrite the Day 22 README symlink')
    shutil.copyfile(root / 'maps/day22-projections/README.md', report)
    print('Packaged Day 22 interactive projection story')


def package_day21(root: Path, destination: Path) -> None:
    """Package the ferry replay and its local browser assets."""
    source = root / 'maps/day21-openstreetmap'
    if not (source / 'map.html').is_file():
        return
    target = destination / 'day21-openstreetmap'
    files = ('map.html', 'app.js', 'replay.mjs', 'style.css', 'README.md', 'map.qa.json',
             'assets/replay.json', 'assets/land.geojson', 'assets/streets.geojson', 'assets/routes.geojson',
             'vendor/maplibre-gl.js', 'vendor/maplibre-gl.css', 'vendor/MAPLIBRE-LICENSE.txt',
             'vendor/barlow-regular.ttf', 'vendor/barlow-condensed-bold.ttf', 'vendor/BARLOW-OFL.txt')
    for name in files:
        relative = Path('index.html' if name == 'map.html' else name)
        if not (source / name).is_file():
            raise ValueError(f'Day 21 asset missing: {name}')
        if any((target / part).is_symlink() for part in (relative, *relative.parents)):
            raise ValueError(f'Refusing to overwrite a Day 21 symlink: {name}')
    for name in files:
        output = target / ('index.html' if name == 'map.html' else name)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
    print('Packaged Day 21 NYC Ferry replay')


def package_day18(root: Path, destination: Path) -> None:
    """Package the corridor experience and processed assets for static hosting."""
    source = root / 'day18-null'
    if not (source / 'map.html').is_file():
        return
    target = destination / 'day18-null'
    files = ('map.html', 'style.css', 'app.js', 'README.md', 'prepare.py', 'requirements.txt',
             'validate.py', 'monotony.py', 'source/topeka-preclosure.json', 'assets/journey.json',
             'assets/monotony.geojson', 'assets/monotony.json', 'assets/monotony-diagnostics.json',
             'DIAGNOSTICS.md', 'assets/states.geojson',
             'assets/qa.json', 'vendor/maplibre-gl.js', 'vendor/maplibre-gl.css',
             'vendor/MAPLIBRE-LICENSE.txt')
    for name in files:
        relative = Path('index.html' if name == 'map.html' else name)
        if not (source / name).is_file():
            raise ValueError(f'Day 18 asset missing: {name}')
        if any((target / part).is_symlink() for part in [relative, *relative.parents]):
            raise ValueError(f'Refusing to overwrite a Day 18 symlink: {name}')
    for name in files:
        output = target / ('index.html' if name == 'map.html' else name)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
    print('Packaged Day 18 westbound I-70 journey')


def package_day17(root: Path, destination: Path) -> None:
    """Package the reviewed five-mile replay; never include raw photo/VIIRS caches."""
    source = root / 'maps/day17-light-dark'
    if not (source / 'map.html').is_file():
        return
    for name in ['data/validation.json', 'data/hybrid-qa.json', 'browser-qa.json', 'frame-qa.json', 'drag-qa.json']:
        if not json.loads((source / name).read_text())['passed']:
            raise ValueError(f'Day 17 checks failed: {name}')
    validation = json.loads((source / 'data/validation.json').read_text())
    if validation['replay_sha256'] != hashlib.sha256((source / 'data/replay.json').read_bytes()).hexdigest():
        raise ValueError('Day 17 validation does not match the flight data')
    files = ['map.html', 'app.js', 'core.js', 'style.css', 'README.md', 'requirements.txt',
             'browser-qa.json', 'frame-qa.json', 'drag-qa.json', 'vendor/three.module.js',
             'vendor/THREE-LICENSE.txt', 'data/replay.json', 'data/routes.geojson',
             'data/profiles.csv', 'data/bounds.json', 'data/sources.json',
             'data/nasa-selection.json', 'data/nasa-sources.json', 'data/hybrid-qa.json',
             'data/validation.json', 'data/jfk-hybrid.png', 'data/den-hybrid.png',
             'data/jfk-brightness.tif', 'data/den-brightness.tif',
             'data/jfk-iss.tif', 'data/den-iss.tif',
             'exports/final-frame.png']
    files.extend(str(p.relative_to(source)) for p in sorted((source / 'scripts').glob('*')) if p.is_file() and p.name != 'capture.cjs')
    target = destination / 'day17-light-dark'
    for name in files:
        relative = Path('index.html' if name == 'map.html' else name)
        if not (source / name).is_file():
            raise ValueError(f'Day 17 asset missing: {name}')
        if any((target / part).is_symlink() for part in [relative, *relative.parents]):
            raise ValueError(f'Refusing to overwrite a Day 17 symlink: {name}')
    for name in files:
        output = target / ('index.html' if name == 'map.html' else name)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
    print('Packaged Day 17 five-mile night-flight replay')


def package_day16(root: Path, destination: Path) -> None:
    """Package only the reviewed GNSS documentary; exclude raw data and old experiments."""
    source = root / 'maps/day16-collaborative'
    if not (source / 'map.html').is_file():
        return
    qa = json.loads((source / 'data/validation.json').read_text())
    browser = json.loads((source / 'browser-qa.json').read_text())
    if not qa['passed'] or not browser['passed']:
        raise ValueError('Day 16 scientific or browser checks failed')
    if qa['dataset_sha256'] != hashlib.sha256((source / 'data/observations.json').read_bytes()).hexdigest():
        raise ValueError('Day 16 validation does not match the dataset')
    files = ['map.html', 'app.js', 'core.js', 'earth.js', 'particles.js', 'style.css',
             'README.md', 'DATA_SOURCES.md', 'requirements.txt', 'browser-qa.json',
             'exports/day16-invisible-symphony.png']
    for folder in ['data', 'vendor', 'scripts']:
        files.extend(str(p.relative_to(source)) for p in sorted((source / folder).iterdir()) if p.is_file())
    target = destination / 'day16-collaborative'
    for name in files:
        relative = Path('index.html' if name == 'map.html' else name)
        if not (source / name).is_file():
            raise ValueError(f'Day 16 asset missing: {name}')
        if any((target / part).is_symlink() for part in [relative, *relative.parents]):
            raise ValueError(f'Refusing to overwrite a Day 16 symlink: {name}')
    for name in files:
        output = target / ('index.html' if name == 'map.html' else name)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
    print('Packaged Day 16 measured GNSS Doppler documentary')


def package_day15(root: Path, destination: Path) -> None:
    """Package the static poster without changing an earlier day's route."""
    source = root / 'maps/day15-inside-out'
    if not (source / 'map.png').is_file():
        return
    qa = json.loads((source / 'qa.json').read_text())
    composition = json.loads((source / 'composition.json').read_text())
    viewer = json.loads((source / 'viewer-tests.json').read_text())
    if not qa['passed'] or not composition['mesh']['closed_manifold'] or not viewer['passed']:
        raise ValueError('Day 15 geographic or mesh validation failed')
    if viewer['viewer_sha256'] != hashlib.sha256((source / 'viewer.js').read_bytes()).hexdigest():
        raise ValueError('Day 15 viewer checks do not match the packaged code')
    if viewer['controls_sha256'] != hashlib.sha256((source / 'vendor/OrbitControls.js').read_bytes()).hexdigest():
        raise ValueError('Day 15 checks do not match the packaged orbit controls')
    files = ('map.html', 'viewer.js', 'viewer.css', 'vendor/three.module.js', 'vendor/OrbitControls.js', 'vendor/THREE-LICENSE.txt', 'map.png', 'road.blend', 'README.md', 'requirements.txt',
             'qa.json', 'composition.json', 'sources.json', 'visual-review.json',
             'download_data.py', 'prepare_data.py', 'build_scene.py', 'validate.py',
             'test_viewer.mjs', 'viewer-tests.json', 'segment.json', 'data/route.json', 'data/instagram-reference.jpg', 'review/segment-candidates.png')
    target = destination / 'day15-inside-out'
    for name in files:
        relative = Path('index.html' if name == 'map.html' else name)
        if not (source / name).is_file():
            raise ValueError(f'Day 15 asset missing: {name}')
        if any((target / part).is_symlink() for part in [relative, *relative.parents]):
            raise ValueError(f'Refusing to overwrite a Day 15 symlink: {name}')
    for name in files:
        output = target / ('index.html' if name == 'map.html' else name)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
    print('Packaged Day 15 US 550 poster and Blender scene')


def package_day14(root: Path, destination: Path) -> None:
    source = root / 'day14-borgesian'
    if not (source / 'map.html').is_file():
        return
    qa = json.loads((source / 'data/qa.json').read_text())
    parks = json.loads((source / 'data/parks.geojson').read_text())['features']
    interiors = json.loads((source / 'data/interiors.geojson').read_text())['features']
    if (not qa['passed'] or len(parks) != qa['parks_mapped'] or
            len({f['properties']['id'] for f in parks}) != len(parks) or
            not any(f['properties'].get('osm') == qa['bench']['osm'] and
                    f['geometry']['coordinates'] == qa['bench']['coordinates']
                    for f in interiors)):
        raise ValueError('Day 14 park count or tour bench validation failed')
    target = destination / 'day14-borgesian'
    for name in DAY14_FILES:
        if not (source / name).is_file():
            raise ValueError(f'Day 14 asset missing: {name}')
        relative = Path('index.html' if name == 'map.html' else name)
        if any((target / part).is_symlink() for part in [relative, *relative.parents]):
            raise ValueError(f'Refusing to overwrite a Day 14 symlink: {name}')
    for name in DAY14_FILES:
        output = target / ('index.html' if name == 'map.html' else name)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
    print(f"Packaged Day 14: {len(parks)} parks and verified OSM bench")


DAY23_FILES = ('map.html', 'app.js', 'core.js', 'routing-worker.js', 'style.css',
               'README.md', 'DATA_SOURCES.md', 'RESEARCH_NOTES.md', 'qa-review.json',
               'curated.json', 'extract_osm.py', 'extract_water.py', 'prepare_data.py',
               'data/restaurants.geojson', 'data/streets.geojson', 'data/context.geojson',
               'data/neighborhoods.geojson', 'data/landmarks.geojson', 'data/routes.geojson',
               'data/network.json', 'data/qa.json', 'data/sources.json',
               'vendor/maplibre-gl.js', 'vendor/maplibre-gl.css', 'vendor/MAPLIBRE-LICENSE.txt',
               'vendor/turf.min.js', 'vendor/TURF-LICENSE.txt', 'vendor/noto-bengali.ttf',
               'vendor/NOTO-OFL.txt')


def package_day23(root: Path, destination: Path) -> None:
    """Package the local Old Dhaka atlas; exclude test harnesses and raw caches."""
    source = root / 'maps/day23-taste'
    if not (source / 'map.html').is_file():
        return
    qa = json.loads((source / 'data/qa.json').read_text())
    if not qa['passed'] or qa['restaurants'] != 22 or qa['unreachable_pairs']:
        raise ValueError('Day 23 geographic checks failed')
    target = destination / 'day23-taste'
    for name in DAY23_FILES:
        if not (source / name).is_file():
            raise ValueError(f'Day 23 asset missing: {name}')
        relative = Path('index.html' if name == 'map.html' else name)
        if target.is_symlink() or any((target / part).is_symlink()
                                     for part in [relative, *relative.parents]):
            raise ValueError(f'Refusing to overwrite a Day 23 symlink: {name}')
    for name in DAY23_FILES:
        output = target / ('index.html' if name == 'map.html' else name)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
    print('Packaged Day 23 Old Dhaka culinary atlas')



def package_day24(root: Path, destination: Path) -> None:
    """Package the Day 24 analysis and artwork; source events load from StatsBomb."""
    source = root / "maps/day24-network"
    if not (source / "map.html").is_file():
        return
    report = json.loads((source / "data/validation.json").read_text())
    if not report["passed"] or report["match"]["stage"] != "Final":
        raise ValueError("Day 24 final validation failed")

    target = destination / "day24-network"
    files = (
        "map.html", "style.css", "main.js", "scene.js", "data.js", "timeline.js", "poster.png",
        "the-geometry-of-glory.mp4", "README.md",
        "data/validation.json", "vendor/statsbomb.svg", "vendor/three.module.min.js",
        "vendor/three.core.min.js", "vendor/OrbitControls.js", "vendor/THREE-LICENSE.txt",
        "fonts/bodoni-moda-latin-wght-normal.woff2", "fonts/manrope-latin-wght-normal.woff2",
        "fonts/BODONI-OFL.txt", "fonts/MANROPE-OFL.txt",
        "fonts/playfair-display-latin-700-normal.woff2", "fonts/PLAYFAIR-OFL.txt",
    )
    for name in files:
        relative = Path("index.html" if name == "map.html" else name)
        if not (source / name).is_file():
            raise ValueError(f"Day 24 asset missing: {name}")
        if any((target / part).is_symlink() for part in (relative, *relative.parents)):
            raise ValueError(f"Refusing to overwrite a Day 24 symlink: {name}")
    for name in files:
        output = target / ("index.html" if name == "map.html" else name)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
    print("Packaged Day 24 Golden Web, 4K poster and cinematic video")


def package_day25(root: Path, destination: Path) -> None:
    """Package the self-contained Day 25 map and its methods."""
    source = root / "maps/day25-is-this-a-map"
    if not (source / "index.html").is_file():
        return

    archive = source / "archive/openwizardmap"
    manifest = json.loads((archive / "data/processed/manifest.json").read_text())
    archived_files = (
        "index.html", "map.js", "styles/map.css", "README.md",
        "vendor/maplibre-gl.js", "vendor/maplibre-gl.css", "vendor/MAPLIBRE-LICENSE.txt",
        "vendor/noto.ttf", "vendor/NOTO-OFL.txt", "vendor/glyphs/Noto Sans Regular/0-255.pbf",
        "data/sketch.txt", "data/processed/manifest.json",
        "output/openwizardmap.png", "output/openwizardmap-linkedin.png", "output/openwizardmap.pdf",
        *(f"data/processed/{layer}.geojson" for layer in manifest["layers"]),
    )
    files = (
        "index.html", "main.js", "timeline.js", "styles/clock.css", "README.md",
        "vendor/three.module.min.js", "vendor/three.core.min.js", "vendor/THREE-LICENSE.txt",
        "assets/fonts/noto.ttf", "assets/fonts/NOTO-OFL.txt", "assets/fonts/PLAYFAIR-OFL.txt",
        "assets/fonts/im-fell-regular.ttf", "assets/fonts/im-fell-italic.ttf", "assets/fonts/IM-FELL-OFL.txt",
        "assets/fonts/eb-garamond.ttf", "assets/fonts/eb-garamond-italic.ttf", "assets/fonts/EB-GARAMOND-OFL.txt",
        "assets/models/weasley-clock.blend", "assets/textures/clock-proof.png",
        "assets/textures/clock-body.png",
        "assets/textures/weasley-cameos.png", "assets/textures/paper-grain.png",
        "output/weasley-clock-poster.png", "output/weasley-clock-poster.pdf",
        "output/weasley-clock-linkedin.png", "output/weasley-clock-animation.mp4",
        "output/weasley-clock-linkedin.mp4",
        *(f"data/processed/{name}" for name in (
            "atlas.json", "clock_events.json", "clock_states.json", "simulation_metadata.json",
            "family_positions.csv", "geofences.geojson", "hazards.geojson", "locations.geojson", "trajectories.geojson",
        )),
        *(f"archive/openwizardmap/{name}" for name in archived_files),
    )
    target = destination / "day25-is-this-a-map"
    for name in files:
        relative = Path(name)
        if not (source / relative).is_file():
            raise ValueError(f"Day 25 asset missing: {name}")
        if any((target / part).is_symlink() for part in (relative, *relative.parents)):
            raise ValueError(f"Refusing to overwrite a Day 25 symlink: {name}")
    for name in files:
        output = target / name
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
    print("Packaged the Day 25 Weasley clock and OpenWizardMap archive")


def package_day26(root: Path, destination: Path) -> None:
    """Package the static Lake Hood poster and both downloadable formats."""
    source = root / "maps/day26-water"
    if not (source / "index.html").is_file():
        return
    target = destination / "day26-water"
    assets = ("index.html", "output/the-airport-that-floats.png", "output/the-airport-that-floats.svg")
    for name in assets:
        relative = Path(name)
        if not (source / relative).is_file():
            raise ValueError(f"Day 26 poster asset missing: {relative}")
        if any((target / part).is_symlink() for part in (relative, *relative.parents)):
            raise ValueError(f"Refusing to overwrite a Day 26 symlink: {relative}")
    for name in assets:
        output = target / name
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)


def package_day27(root: Path, destination: Path) -> None:
    """Package the Atlanta replay, poster, and supporting diagnostics."""
    source = root / "maps/day27-new-tool"
    if not (source / "index.html").is_file():
        return
    target = destination / "day27-new-tool"
    assets = [
        "index.html", "replay.css", "replay.js", "README.md", "FEASIBILITY.md",
        "qa.json", "extraction.json", "fonts/barlow-regular.ttf",
        "fonts/barlow-condensed-bold.ttf", "fonts/BARLOW-OFL.txt",
        "output/why-planes-fly-in-circles.png", "output/why-planes-fly-in-circles.mp4",
        "diagnostics/arrivals-250km.png",
    ]
    for pattern in ("event-*.png", "audit-*.png"):
        assets.extend(path.relative_to(source) for path in sorted((source / "diagnostics").glob(pattern)))
    for name in assets:
        relative = Path(name)
        if not (source / relative).is_file():
            raise ValueError(f"Day 27 replay asset missing: {relative}")
        if any((target / part).is_symlink() for part in (relative, *relative.parents)):
            raise ValueError(f"Refusing to overwrite a Day 27 symlink: {relative}")
    for name in assets:
        output = target / name
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)


def package_day28(root: Path, destination: Path) -> None:
    """Package the Dhaka animation and its map data notes."""
    source = root / "maps/day28-feeling"
    if not (source / "index.html").is_file():
        return
    target = destination / "day28-feeling"
    assets = ("index.html", "README.md", "map.qa.json",
              "output/city-of-mosques.mp4", "output/city-of-mosques.png")
    for name in assets:
        relative = Path(name)
        output = target / relative
        if not (source / relative).is_file():
            raise ValueError(f"Day 28 animation asset missing: {relative}")
        if any((target / part).is_symlink() for part in (relative, *relative.parents)):
            raise ValueError(f"Refusing to overwrite a Day 28 symlink: {relative}")
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, output)


def package_day29(root: Path, destination: Path) -> None:
    """Package the Lahaina posters, signed raster, and reproduction notes."""
    source = root / "maps/day29-raster"
    if not (source / "output/lahaina.png").is_file():
        return
    target = destination / "day29-raster"
    for name in ("README.md", "build.py", "before_after.py", "output/lahaina.png",
                 "output/lahaina-before-after.png", "output/lahaina-before-after-amber.png",
                 "output/lahaina-before-after-brick-red.png", "surface_change.py",
                 "output/lahaina-surface-change.png", "triptych.py",
                 "output/lahaina-triptych.png", "output/lahaina-dnbr.tif"):
        relative = Path(name)
        if any((target / part).is_symlink() for part in (relative, *relative.parents)):
            raise ValueError(f"Refusing to overwrite a Day 29 symlink: {relative}")
        output = target / relative
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, output)


def package_day30(root: Path, destination: Path) -> None:
    """Package the drawing and any available print worksheets."""
    source = root / "maps/day30-pen-paper"
    target = destination / "day30-pen-paper"
    drawing = source / "drawing.jpeg"
    if drawing.is_file():
        if target.is_symlink() or (target / drawing.name).is_symlink():
            raise ValueError(f"Refusing to overwrite a Day 30 symlink: {drawing.name}")
        target.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(drawing, target / drawing.name)

    source = source / "output/pdf"
    files = ("bangladesh-grid-reference.pdf", "bangladesh-grid-tracing.pdf")
    if not any((source / name).is_file() for name in files):
        return
    for name in files:
        if not (source / name).is_file():
            raise ValueError(f"Day 30 worksheet missing: {name}")
        if target.is_symlink() or (target / name).is_symlink():
            raise ValueError(f"Refusing to overwrite a Day 30 symlink: {name}")
    target.mkdir(parents=True, exist_ok=True)
    for name in files:
        shutil.copyfile(source / name, target / name)


def package_day23_poster(root: Path, destination: Path) -> None:
    source = root / 'maps/day23-taste'
    target = destination / 'day23-taste'
    files = {'poster.html': 'index.html', 'poster.png': 'poster.png'}
    if not any((source / name).is_file() for name in files):
        return
    for name, output in files.items():
        if not (source / name).is_file():
            raise ValueError(f'Day 23 poster asset missing: {name}')
        if target.is_symlink() or (target / output).is_symlink():
            raise ValueError(f'Refusing to overwrite a Day 23 symlink: {output}')
    target.mkdir(parents=True, exist_ok=True)
    for name, output in files.items():
        shutil.copyfile(source / name, target / output)
    print('Packaged Day 23 Old Dhaka poster')


DAY12_FILES = ('map.html', 'app.js', 'core.js', 'particles.js', 'style.css',
               'README.md', 'DATA_SOURCES.md', 'qa-review.json',
               'data/transmission.geojson', 'data/context.geojson',
               'data/routes.json', 'data/sources.json', 'data/world.geojson',
               'vendor/maplibre-gl.js', 'vendor/maplibre-gl.css', 'vendor/LICENSE.txt')


def package_day12(root: Path, destination: Path) -> None:
    """Package local assets, excluding raw caches and browser test harnesses."""
    source = root / 'maps/day12-power'
    if not (source / 'map.html').is_file():
        return
    target = destination / 'day12-power'
    for name in DAY12_FILES:
        if not (source / name).is_file():
            raise ValueError(f'Day 12 asset missing: {name}')
        relative = Path('index.html' if name == 'map.html' else name)
        if target.is_symlink() or any((target / part).is_symlink()
                                     for part in [relative, *relative.parents]):
            raise ValueError(f'Refusing to overwrite a Day 12 symlink: {name}')
    for name in DAY12_FILES:
        output = target / ('index.html' if name == 'map.html' else name)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
    print('Packaged Day 12 Hoover Dam transmission exhibit')


DAY11_CITIES = ('dhaka', 'new-york', 'mumbai', 'london', 'tokyo', 'cairo',
                'bangkok', 'sydney', 'istanbul', 'sao-paulo', 'johannesburg', 'mexico-city')
DAY11_FILES = ('map.html', 'app.js', 'style.css', 'README.md', 'DATA_SOURCES.md',
               'recordings.json', 'qa-review.json', 'streets/qa.json') + tuple(
                   f'streets/{city}.svg' for city in DAY11_CITIES) + tuple(
                   f'traffic-audio/{city}.mp3' for city in DAY11_CITIES)


def package_day11(root: Path, destination: Path) -> None:
    """Copy only Day 11 public assets; never replace any earlier day."""
    source = root / 'maps/day11-sound'
    if not (source / 'map.html').is_file():
        return
    target = destination / 'day11-sound'
    for name in DAY11_FILES:
        if not (source / name).is_file():
            raise ValueError(f'Day 11 asset missing: {name}')
        relative = Path('index.html' if name == 'map.html' else name)
        if target.is_symlink() or any((target / part).is_symlink()
                                     for part in [relative, *relative.parents]):
            raise ValueError(f'Refusing to overwrite a Day 11 symlink: {name}')
    for name in DAY11_FILES:
        output = target / ('index.html' if name == 'map.html' else name)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
    print('Packaged Day 11 traffic gallery and credited field recordings')


DAY10_FILES = ('map.html', 'app.js', 'geo.js', 'style.css', 'README.md', 'qa-review.json',
               'data/earth.jpg', 'data/admin_0_countries.geojson',
               'data/geography_marine_polys.geojson', 'data/sources.json')


def package_day10(root: Path, destination: Path) -> None:
    """Package the antipode exhibit and its local Cesium runtime."""
    source = root / 'maps/day10-prompting-only'
    if not (source / 'map.html').is_file():
        return
    qa = json.loads((source / 'qa-review.json').read_text())
    if qa['geographic_tests']['result'] != 'PASS' or qa['browser']['result'] != 'PASS':
        raise ValueError('Day 10 geographic/browser QA has not passed')
    for name, digest in qa['assets_sha256'].items():
        if hashlib.sha256((source / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Day 10 asset changed after QA: {name}')
    files = (*DAY10_FILES, *(str(p.relative_to(source)) for p in sorted((source / 'vendor').rglob('*')) if p.is_file()))
    if not (source / 'vendor/Cesium/Cesium.js').is_file():
        raise ValueError('Day 10 bundled Cesium runtime is missing')
    target = destination / 'day10-prompting-only'
    for name in files:
        if not (source / name).is_file() or (source / name).is_symlink():
            raise ValueError(f'Day 10 asset missing or symlinked: {name}')
        relative = Path('index.html' if name == 'map.html' else name)
        if target.is_symlink() or any((target / part).is_symlink() for part in [relative, *relative.parents]):
            raise ValueError(f'Refusing to overwrite a Day 10 symlink: {name}')
    for name in files:
        output = target / ('index.html' if name == 'map.html' else name)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, output)
    print('Packaged Day 10 antipode globe, geography and local Cesium runtime')


def day6_artifacts(root: Path) -> Path | None:
    source = root / 'maps/day06-vintage'
    if not (source / 'exports/day06_telluride.png').exists():
        return None
    qa = json.loads((source / 'validation.json').read_text())
    layout = json.loads((source / 'map.qa.json').read_text())
    if not qa['passed'] or not qa['all_print_layers_vector'] or qa['archival_rasters_used']:
        raise ValueError('Day 6 vector map validation failed')
    if hashlib.sha256((source / 'exports/day06_telluride.png').read_bytes()).hexdigest() != layout['png_sha256']:
        raise ValueError('Day 6 poster changed after QA')
    web = json.loads((source / 'web.qa.json').read_text())
    if not web['automated_checks_passed']:
        raise ValueError('Day 6 interactive checks failed')
    for name, digest in web['asset_sha256'].items():
        if hashlib.sha256((source / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Day 6 browser asset changed after QA: {name}')
    for name in ('map.html', *DAY6_FILES, *DAY6_WEB_FILES, *DAY6_EXPORTS):
        if not (source / name).is_file():
            raise ValueError(f'Day 6 artifact missing: {name}')
    return source


def day5_artifacts(root: Path) -> tuple[Path, dict] | None:
    source = root / 'maps/day05-sight'
    if not (source / 'map.html').exists():
        return None
    qa = json.loads((source / 'layout.qa.json').read_text())
    if not qa.get('publication_authorized'):
        raise ValueError('Day 5 publication has not been authorized')
    data = None
    for name in ('map.html', *DAY5_FILES):
        if not (source / name).is_file():
            raise ValueError(f'Day 5 artifact missing: {name}')
    for name, digest in qa['release_sha256'].items():
        if hashlib.sha256((source / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Day 5 artifact changed after QA: {name}')
    for name in ('map.html',):
        match = re.search(r'const MAP_DATA=(\{[^\n]+\});', (source / name).read_text())
        if not match:
            raise ValueError(f'Day 5 embedded events missing: {name}')
        embedded = json.loads(match[1])
        if data is not None and embedded != data:
            raise ValueError('Day 5 embedded data disagree')
        data = embedded
        if len(data['shots']) != qa['markers'] or len({s['source_event_id'] for s in data['shots']}) != qa['markers']:
            raise ValueError('Day 5 event count or identifiers disagree')
        if sum(s['is_goal'] for s in data['shots']) != data['summary']['goals']:
            raise ValueError('Day 5 goal count disagrees')
    return source, data


def day4_artifacts(root: Path) -> tuple[Path, dict] | None:
    source = root / 'maps/day04-clusters'
    if not (source / 'map.qa.json').exists():
        return None
    qa = json.loads((source / 'map.qa.json').read_text())
    for field in ('all_points_match_dataset', 'all_points_in_manhattan',
                  'explicit_halal_evidence_all_locations',
                  'dbscan_recomputed_projected_metres',
                  'all_envelopes_valid_and_cover_members', 'labels_match_clusters'):
        if not qa[field]:
            raise ValueError(f'Day 4 QA failed: {field}')
    for name, digest in {**qa['artifact_sha256'], 'map.html': qa['html_sha256'],
                         'config.json': qa['config_sha256']}.items():
        if hashlib.sha256((source / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Day 4 changed after QA: {name}')
    match = re.search(r'const MAP_DATA=(\{[^\n]+\});', (source / 'map.html').read_text())
    if not match:
        raise ValueError('Day 4 embedded data missing')
    data = json.loads(match[1])
    if data['stats'] != qa['statistics'] or len(data['points']) != qa['locations']:
        raise ValueError('Day 4 map and QA disagree')
    for name in DAY4_FILES:
        if not (source / name).is_file():
            raise ValueError(f'Day 4 public artifact missing: {name}')
    return source, data


def day3_artifacts(root: Path) -> tuple[Path, dict] | None:
    source = root / 'maps/day03-polygons'
    if not (source / 'map.html').exists():
        return None
    qa = json.loads((source / 'map.qa.json').read_text())
    context = json.loads((source / 'context.qa.json').read_text())
    if not qa['nested'] or not qa['valid_geometries']:
        raise ValueError('Day 3 accessibility QA failed')
    for filename, recorded in [('config.json', qa['config_sha256']),
                               ('context-config.json', context['context_config_sha256']),
                               ('farmgate_accessibility.geojson', context['cumulative_isochrone_sha256'])]:
        if hashlib.sha256((source / filename).read_bytes()).hexdigest() != recorded:
            raise ValueError('Day 3 data or configuration changed after QA')
    for filename in ['map.html', 'poster.html']:
        match = re.search(r'const MAP_DATA=(\{[^\n]+\});', (source / filename).read_text())
        if not match:
            raise ValueError('Day 3 is missing embedded map data')
        data = json.loads(match[1])
        if data['stats'] != qa['statistics'] or data['city_percentage'] != context['percentage_45min']:
            raise ValueError('Day 3 poster and calculated statistics disagree')
    if abs(context['intersection_45min_km2'] / context['city_area_km2'] * 100 - context['percentage_45min']) > 1e-9:
        raise ValueError('Day 3 city percentage balance failed')
    for name in DAY3_FILES:
        if not (source / name).is_file():
            raise ValueError(f'Day 3 public artifact is missing: {name}')
    return source, data


def day2_artifacts(root: Path) -> tuple[Path, dict] | None:
    source = root / "maps/day02-lines"
    if not (source / "map.html").exists():
        return None
    match = re.search(r"const MAP_DATA = (\{[^\n]+\});", (source / "map.html").read_text())
    if not match:
        raise ValueError("Day 2 is missing its embedded trail data")
    data = json.loads(match[1])
    qa = json.loads((source / "map.qa.json").read_text())
    trails = data["trails"]
    if not trails or len(trails) != qa["mapped_segments"] or data["totals"] != qa["totals"]:
        raise ValueError("Day 2 map and QA disagree; regenerate both")
    if len({t["id"] for t in trails}) != len(trails):
        raise ValueError("Duplicate Day 2 segment identifiers")
    if sum(len(t["points"]) for t in trails) != qa["elevation_samples"]:
        raise ValueError("Day 2 sample count disagrees with QA")
    return source, data


def build(root: Path = ROOT, destination: Path | None = None) -> Path:
    destination = destination or root / "_site"
    second_day = day2_artifacts(root)
    third_day = day3_artifacts(root)
    fourth_day = day4_artifacts(root)
    fifth_day = day5_artifacts(root)
    sixth_day = day6_artifacts(root)
    source = root / "maps/day01-points"
    html = source / "map.html"
    qa = source / "map.qa.json"
    text = html.read_text()
    match = re.search(r"const jsonInput = (\{[\s\S]*?\n\});", text)
    if not match:
        raise ValueError("Generated map is missing deck.gl configuration; regenerate it first")
    config = json.loads(match[1])
    points = next(layer["data"] for layer in config["layers"] if layer["id"] == "crash-points")
    summary = json.loads(qa.read_text())
    if not points or len(points) != summary["mapped_incidents"]:
        raise ValueError("Map and QA counts disagree; regenerate both before publishing")
    for relative in ["index.html", "day01/index.html", "day01/map.qa.json", "day01/map.results.md",
                     "day01-points/index.html", "day01-points/map.qa.json", "day01-points/map.results.md"]:
        if (destination / relative).is_symlink():
            raise ValueError(f"Refusing to overwrite a symlink: {relative}")
    day = destination / "day01-points"
    if second_day:
        for relative in ["day02-lines", "day02-lines/index.html", "day02-lines/map.qa.json",
                         "day02-lines/map.results.md", "day02-lines/README.md"]:
            if (destination / relative).is_symlink():
                raise ValueError(f"Refusing to overwrite a symlink: {relative}")
    if third_day:
        for name in ('', 'index.html', *DAY3_FILES):
            if (destination / 'day03-polygons' / name).is_symlink():
                raise ValueError(f'Refusing to overwrite a Day 3 symlink: {name}')
    if fourth_day:
        for name in ('', 'index.html', *DAY4_FILES):
            if (destination / 'day04-clusters' / name).is_symlink():
                raise ValueError(f'Refusing to overwrite a Day 4 symlink: {name}')
    if fifth_day:
        for name in ('', 'index.html', 'interactive.html', *DAY5_FILES):
            if (destination / 'day05-sight' / name).is_symlink():
                raise ValueError(f'Refusing to overwrite a Day 5 symlink: {name}')
    day.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(root / "templates/portfolio-index.html", destination / "index.html")
    gallery = root / "assets/gallery"
    if gallery.is_dir():
        target = destination / "gallery"
        if target.is_symlink():
            raise ValueError("Refusing to overwrite the gallery symlink")
        target.mkdir(exist_ok=True)
        for day_number in range(1, 31):
            name = f"day-{day_number:02}.webp"
            if (target / name).is_symlink():
                raise ValueError(f"Refusing to overwrite a gallery symlink: {name}")
            shutil.copyfile(gallery / name, target / name)
    shutil.copyfile(html, day / "index.html")
    shutil.copyfile(qa, day / "map.qa.json")
    report = (source / "map.results.md").read_text().replace("(map.html)", "(index.html)")
    (day / "map.results.md").write_text(report)
    # Preserve previously shared Day 1 URLs, while using the named theme path.
    previous = destination / "day01"
    previous.mkdir(parents=True, exist_ok=True)
    (previous / "index.html").write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta http-equiv="refresh" content="0;url=../day01-points/">'
        '<title>Day 1 — Points</title></head><body>'
        '<a href="../day01-points/">Open Day 1 — Points</a></body></html>')
    shutil.copyfile(qa, previous / "map.qa.json")
    (previous / "map.results.md").write_text(report)
    if second_day:
        source2, data2 = second_day
        day2 = destination / "day02-lines"
        day2.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source2 / "map.html", day2 / "index.html")
        shutil.copyfile(source2 / "map.qa.json", day2 / "map.qa.json")
        shutil.copyfile(source2 / "README.md", day2 / "README.md")
        report2 = (source2 / "map.results.md").read_text().replace("(map.html)", "(index.html)")
        (day2 / "map.results.md").write_text(report2)
        print(f'Packaged {len(data2["trails"]):,} Day 2 trail segments')
    if third_day:
        source3, _ = third_day
        day3 = destination / 'day03-polygons'
        day3.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source3 / 'map.html', day3 / 'index.html')
        for name in DAY3_FILES:
            if name.endswith('.md'):
                (day3 / name).write_text((source3 / name).read_text().replace('(map.html)', '(index.html)'))
            else:
                shutil.copyfile(source3 / name, day3 / name)
        print('Packaged Day 3 metro accessibility, poster and public polygon data')
    if fourth_day:
        source4, data4 = fourth_day
        day4 = destination / 'day04-clusters'
        day4.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source4 / 'map.html', day4 / 'index.html')
        for name in DAY4_FILES:
            if name.endswith('.md'):
                (day4 / name).write_text((source4 / name).read_text().replace('(map.html)', '(index.html)'))
            else:
                shutil.copyfile(source4 / name, day4 / name)
        print(f"Packaged {len(data4['points'])} Day 4 halal food locations")
    if fifth_day:
        source5, data5 = fifth_day
        day5 = destination / 'day05-sight'
        day5.mkdir(parents=True, exist_ok=True)
        # One compact map; preserve old published URLs as redirects.
        shutil.copyfile(source5 / 'map.html', day5 / 'index.html')
        redirect = '<!doctype html><html lang="en"><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=./"><title>What Messi Saw</title><a href="./">Open the map</a></html>\n'
        (day5 / 'interactive.html').write_text(redirect)
        for name in DAY5_FILES:
            if name == 'poster.html':
                (day5 / name).write_text(redirect)
            elif name.endswith('.md'):
                (day5 / name).write_text((source5 / name).read_text().replace('(map.html)', '(index.html)'))
            else:
                shutil.copyfile(source5 / name, day5 / name)
        print(f"Packaged {len(data5['shots'])} Day 5 shots and the approved portrait")
    if sixth_day:
        day6 = destination / 'day06-vintage'
        for name in ('', 'index.html', *DAY6_FILES, *DAY6_WEB_FILES, *DAY6_EXPORTS):
            if (day6 / name).is_symlink():
                raise ValueError(f'Refusing to overwrite a Day 6 symlink: {name}')
        day6.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(sixth_day / 'map.html', day6 / 'index.html')
        for name in (*DAY6_FILES, *DAY6_WEB_FILES, *DAY6_EXPORTS):
            (day6 / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(sixth_day / name, day6 / name)
        print('Packaged Day 6 interactive vector atlas and 11.25 MP print export')
    source7 = root / 'maps/day07-10-minute'
    if (source7 / 'map.html').is_file():
        day7 = destination / 'day07-10-minute'
        for name in ('', 'index.html', 'day7.png', 'README.md'):
            if (day7 / name).is_symlink():
                raise ValueError(f'Refusing to overwrite a Day 7 symlink: {name}')
        day7.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source7 / 'map.html', day7 / 'index.html')
        for name in ('day7.png', 'README.md'):
            shutil.copyfile(source7 / name, day7 / name)
        print('Packaged Day 7 approved screenshot and supplied caption')
    source8 = root / 'maps/day08-utopia'
    if (source8 / 'map.html').is_file():
        qa8 = json.loads((source8 / 'map.qa.json').read_text())
        if not qa8['passed'] or qa8['network_components'] != 1:
            raise ValueError('Day 8 network validation failed')
        day8 = destination / 'day08-utopia'
        files8 = ('map.html', 'poster.png', 'poster.svg', 'poster.html', 'poster-export.json', 'day08-utopia-final.png',
                  'poster-offsets.json', 'poster-layout.qa.json', 'README.md', 'map.qa.json',
                  'source-manifest.json', 'benchmark.json', 'stations.geojson', 'routes.geojson',
                  'existing-stations.geojson', 'existing-routes.geojson', 'context.geojson', 'boundaries.geojson',
                  'study-region.geojson', 'streets.geojson', 'basemap-water.geojson',
                  'basemap-highways.geojson', 'web.qa.json', 'explorer.js')
        for name in ('', 'index.html', *files8):
            if (day8 / name).is_symlink():
                raise ValueError(f'Refusing to overwrite a Day 8 symlink: {name}')
        day8.mkdir(parents=True, exist_ok=True)
        for name in files8:
            shutil.copyfile(source8 / name, day8 / ('index.html' if name == 'map.html' else name))
        print('Packaged Day 8 fictional DFW subway and poster')
    source9 = root / 'maps/day09-urban-rural'
    if (source9 / 'map.html').is_file():
        day9 = destination / 'day09-urban-rural'
        files9 = ('map.html', 'app.js', 'cinematic-core.js', 'style.css', 'README.md',
                  'source-manifest.json', 'qa-review.json', 'elevation-check.json',
                  'data/nasa-blue-marble.jpg', 'data/history.json',
                  'data/history-footprints.geojson', 'data/history-changes.geojson',
                  *(str(p.relative_to(source9)) for p in sorted((source9 / 'data/history').glob('*.png'))))
        for name in ('', 'index.html', 'data', *files9):
            if (day9 / name).is_symlink():
                raise ValueError(f'Refusing to overwrite a Day 9 symlink: {name}')
        for name in files9:
            if not (source9 / name).is_file():
                raise ValueError(f'Day 9 artifact missing: {name}')
        day9.mkdir(parents=True, exist_ok=True)
        for name in files9:
            target9 = day9 / ('index.html' if name == 'map.html' else name)
            target9.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source9 / name, target9)
        print('Packaged Day 9 Cesium landscape and processed GIS layers')
    package_day22(root, destination)
    package_day21(root, destination)
    package_day20(root, destination)
    package_day19(root, destination)
    package_day18(root, destination)
    package_day17(root, destination)
    package_day16(root, destination)
    package_day15(root, destination)
    package_day14(root, destination)
    package_day13(root, destination)
    package_day23_poster(root, destination)
    package_day24(root, destination)
    package_day25(root, destination)
    package_day26(root, destination)
    package_day27(root, destination)
    package_day28(root, destination)
    package_day29(root, destination)
    package_day30(root, destination)
    package_day12(root, destination)
    package_day11(root, destination)
    package_day10(root, destination)
    (destination / ".nojekyll").touch()
    print(f"Packaged {len(points):,} crash events for Pages: {destination}")
    return destination


if __name__ == "__main__":
    build()
