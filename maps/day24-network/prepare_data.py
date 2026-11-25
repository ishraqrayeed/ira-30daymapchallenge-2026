"""Build the Golden Web from a pinned StatsBomb Open Data snapshot."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pandas as pd

DAY = Path(__file__).resolve().parent
CACHE = DAY.parents[1] / "data/raw/day24-network"
REV = "4b73468fc5b0f1950f9f66fada70ad3a4f9327cb"
BASE = f"https://raw.githubusercontent.com/hudl/open-data/{REV}/data"
PITCH = np.array([120, 80])
GOAL = np.array([120, 40])
SCALE = np.array([105, 68]) / PITCH


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write(path, value, indent=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=indent) + "\n")
    temp.replace(path)


def build(refresh):
    checksums = {}

    def fetch(name):
        path = CACHE / REV / name
        try:
            if refresh or not path.is_file():
                with urlopen(f"{BASE}/{name}", timeout=35) as response:
                    raw = response.read()
                data = json.loads(raw)
                path.parent.mkdir(parents=True, exist_ok=True)
                temp = path.with_suffix(".download")
                temp.write_bytes(raw)
                temp.replace(path)
            else:
                raw = path.read_bytes()
                data = json.loads(raw)
        except Exception as exc:
            raise ValueError(f"Unable to load StatsBomb {name}: {exc}") from exc
        checksums[name] = sha256(raw).hexdigest()
        return data

    seasons = [c for c in fetch("competitions.json")
               if (c["competition_name"], c["competition_gender"], c["season_name"])
               == ("FIFA World Cup", "male", "2022")]
    require(len(seasons) == 1, "Expected one men's FIFA World Cup 2022 season")
    competition, season = (seasons[0][key] for key in ("competition_id", "season_id"))
    fixtures = fetch(f"matches/{competition}/{season}.json")
    finals = [m for m in fixtures if m["competition_stage"]["name"] == "Final"
              and m["match_date"] == "2022-12-18"
              and {m["home_team"]["home_team_name"], m["away_team"]["away_team_name"]}
              == {"Argentina", "France"}]
    require(len(finals) == 1, "Expected one Argentina–France final on 2022-12-18")
    match = finals[0]
    match_id = match["match_id"]
    argentina_home = match["home_team"]["home_team_name"] == "Argentina"
    side = "home" if argentina_home else "away"
    team = match[f"{side}_team"][f"{side}_team_id"]

    events = fetch(f"events/{match_id}.json")
    messi = [e for e in events if e.get("player", {}).get("name") == "Lionel Andrés Messi Cuccittini"
             and e["team"]["id"] == team]
    players = {e["player"]["id"] for e in messi}
    require(len(players) == 1, "Could not identify a unique Messi player ID")
    shot_medians = {}
    for period in range(1, 5):
        shot_origins = [e["location"][0] for e in events if e["period"] == period
                        and e["type"]["name"] == "Shot" and e["team"]["id"] == team]
        require(shot_origins and np.median(shot_origins) > 90,
                f"Orientation check failed for period {period}")
        shot_medians[period] = float(np.median(shot_origins))
    shootout = Counter(e["team"]["name"] for e in events if e["period"] == 5
                      and e["type"]["name"] == "Shot" and e["shot"]["outcome"]["name"] == "Goal")
    require(set(shootout) == {"Argentina", "France"}, "Shootout score could not be verified")

    passes = [e for e in messi if e["type"]["name"] == "Pass"]
    require(all(e["type"]["id"] == 30 for e in passes), "Pass type ID mismatch")
    attempts = sorted((e for e in passes if 1 <= e["period"] <= 4),
                      key=lambda e: (e["period"], e["timestamp"], e["index"]))
    require({e["period"] for e in attempts} == {1, 2, 3, 4}, "Expected passes in all playing periods")
    records, arcs = [], []
    by_id = {e["id"]: e for e in events}
    receipts = 0
    for e in attempts:
        p = e["pass"]
        coords = np.array([e["location"], p["end_location"]], dtype=float)
        require(coords.shape == (2, 2) and np.isfinite(coords).all()
                and (coords >= 0).all() and (coords <= PITCH).all(),
                f"Invalid pass coordinates {e['id']}: {coords}")
        require("outcome" not in p or p["outcome"].get("name") in
                {"Incomplete", "Out", "Pass Offside", "Unknown", "Injury Clearance"},
                f"Unexpected outcome {e['id']}: {p.get('outcome')}")
        complete = "outcome" not in p
        for related_id in e.get("related_events", []):
            receipt = by_id[related_id]
            if receipt["type"]["name"] == "Ball Receipt*" and p.get("recipient") == receipt.get("player"):
                receipt_complete = "outcome" not in receipt.get("ball_receipt", {})
                require(complete == receipt_complete, f"Linked receipt disagrees for {e['id']}")
                receipts += 1

        start, end = coords
        gain = np.linalg.norm((GOAL - start) * SCALE) - np.linalg.norm((GOAL - end) * SCALE)
        progressive = bool(complete and gain >= 10)
        shot_assist = p.get("shot_assist", False)
        goal_assist = p.get("goal_assist", False)
        require(not (shot_assist or goal_assist) or complete, "An assist is marked unsuccessful")
        records.append({
            "event_id": e["id"], "event_index": e["index"], "match_id": match_id,
            "opponent": "France", "match_date": match["match_date"],
            **{key: e[key] for key in ("period", "timestamp", "minute", "second")},
            "start": e["location"], "end": p["end_location"], "outcome": p.get("outcome"),
            "recipient": p.get("recipient"), "length": p["length"], "height": p["height"],
            "pass_attributes": {key: value for key, value in p.items() if key not in
                                {"outcome", "recipient", "length", "height", "end_location"}},
            "event_flags": {key: e[key] for key in ("under_pressure", "off_camera", "out") if key in e},
            "completed": complete, "progressive": progressive, "goal_gain_m": round(float(gain), 4),
            "shot_assist": shot_assist, "goal_assist": goal_assist,
        })
        points = (coords - PITCH / 2) * SCALE
        require(np.allclose(points / SCALE + PITCH / 2, coords), "Mapping round trip failed")
        category = 3 if shot_assist or goal_assist else 2 if progressive else int(complete)
        arcs.append([*points.round(6).flatten().tolist(), category])

    frame = pd.DataFrame(records)
    require(frame.event_id.is_unique and len(arcs) == len(frame), "Pass count or uniqueness failed")
    completed = frame.loc[frame.completed]
    require(completed.recipient.notna().all(), "A completed pass is missing a recipient")
    recipients = Counter()
    names = {}
    for recipient in completed.recipient:
        recipients[recipient["id"]] += 1
        names[recipient["id"]] = recipient["name"]
    # Counter keeps the order of first receipt when counts tie.
    surname_override = {"Rodrigo Javier De Paul": "De Paul", "Enzo Fernandez": "Fernández",
                        "Alexis Mac Allister": "Mac Allister",
                        "Ángel Fabián Di María Hernández": "Di María", "Nahuel Molina Lucero": "Molina"}
    connections = [{"player_id": pid, "name": names[pid],
                    "surname": surname_override.get(names[pid], names[pid].split()[-1]), "count": count}
                   for pid, count in recipients.most_common()]
    summary = {
        "attempted": len(frame), "completed": len(completed),
        "completion_pct": round(100 * len(completed) / len(frame), 1),
        "progressive": int(frame.progressive.sum()), "shot_assists": int(frame.shot_assist.sum()),
        "goal_assists": int(frame.goal_assist.sum()), "connections": connections,
    }
    outcomes = Counter(r["outcome"]["name"] if r["outcome"] else "Absent (completed)" for r in records)
    field_score = [match["home_score"], match["away_score"]]
    if not argentina_home:
        field_score.reverse()
    shots = []
    for e in messi:
        if e["type"]["name"] != "Shot":
            continue
        shot = e["shot"]
        coords = np.array([e["location"], shot["end_location"][:2]], dtype=float)
        require(coords.shape == (2, 2) and np.isfinite(coords).all() and
                (coords >= 0).all() and (coords <= PITCH).all(), f"Invalid shot coordinates {e['id']}")
        shots.append({"event_id": e["id"], "event_index": e["index"], "match_id": match_id,
                      **{key: e[key] for key in ("period", "timestamp", "minute", "second")},
                      "start": e["location"], "end": shot["end_location"],
                      "outcome": shot["outcome"]["name"], "shot_type": shot["type"]["name"]})
    match_shots = [shot for shot in shots if shot["period"] < 5]
    messi_goals = [shot for shot in match_shots if shot["outcome"] == "Goal"]
    require(len(messi_goals) == 2 and sum(s["period"] == 5 for s in shots) == 1,
            "Expected two Messi match goals and one shootout attempt")
    score_events = [{"team": e["team"]["name"], "period": e["period"], "timestamp": e["timestamp"],
                     "minute": e["minute"], "event_index": e["index"], "goal": e["shot"]["outcome"]["name"] == "Goal"}
                    for e in events if e["type"]["name"] == "Shot" and
                    (e["period"] == 5 or e["shot"]["outcome"]["name"] == "Goal")]
    match_goals = Counter(e["team"] for e in score_events if e["period"] < 5)
    require([match_goals["Argentina"], match_goals["France"]] == field_score, "Final score mismatch")
    report = {
        "passed": True, "revision": REV, "competition_id": competition, "season_id": season,
        "team_id": team, "player_id": players.pop(), "raw_sha256": checksums,
        "match": {"match_id": match_id, "opponent": "France", "date": match["match_date"],
                  "stage": match["competition_stage"]["name"], "score": field_score,
                  "penalties": [shootout["Argentina"], shootout["France"]]},
        "outcomes": dict(outcomes), "summary": summary,
        "shots": {"match": len(match_shots), "goals": len(messi_goals), "shootout": len(shots) - len(match_shots)},
        "score_events": score_events, "linked_receipts_verified": receipts,
        "shootout_passes_excluded": sum(e["period"] == 5 for e in passes),
        "playing_period_attempts": {int(p): int(n) for p, n in frame.period.value_counts().sort_index().items()},
        "argentina_shot_median_x_by_period": shot_medians,
        "render_categories": dict(Counter(row[4] for row in arcs)),
        "coordinate_samples": [
            {"source": [[0, 0], [120, 80]], "scene_xz": [[-52.5, -34], [52.5, 34]]},
            {"source": [[60, 40], [120, 40]], "scene_xz": [[0, 0], [52.5, 0]]},
        ],
    }
    write(CACHE / "validated-passes.json", {"revision": REV, "match": report["match"],
                                           "summary": summary, "passes": records,
                                           "shots": sorted(shots, key=lambda s: (s["period"], s["timestamp"], s["event_index"])),
                                           "score_events": score_events}, indent=2)
    write(CACHE / "web.json", {"summary": summary, "arcs": arcs})
    write(DAY / "data/validation.json", report, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="re-download all inputs from the pinned commit")
    args = parser.parse_args()
    try:
        build(args.refresh)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(1, f"Day 24 validation failed: {exc}\n")
