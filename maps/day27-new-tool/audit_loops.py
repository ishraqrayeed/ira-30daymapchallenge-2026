"""Review unhighlighted loop-like trajectories in the approved replay."""

import argparse
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from diagnostics import profile
from holds import Thresholds, detect
from render import END, HERE, START


def audit(analysis, output):
    arrivals = pd.read_parquet(analysis / "arrivals.parquet")
    events = pd.read_csv(analysis / "events.csv")
    for column in ("start_utc", "end_utc"):
        events[column] = pd.to_datetime(events[column], format="mixed")
    thresholds = Thresholds()
    tests = {
        "duration": replace(thresholds, maximum_seconds=630),
        "vertical": replace(
            thresholds,
            maximum_altitude_spread_ft=6500,
            maximum_combined_spread_ft=6500,
            minimum_altitude_ft=1500,
        ),
        "broad": replace(
            thresholds,
            maximum_seconds=700,
            minimum_rotation=280,
            maximum_rotation=440,
            minimum_consistency=0.73,
            maximum_closure_m=7500,
            maximum_closure_fraction=0.30,
            maximum_altitude_spread_ft=6500,
            maximum_combined_spread_ft=6500,
            minimum_altitude_ft=1500,
        ),
    }
    examples = {
        ("duration", "a3a8ba", 18, 28): "DAL664",
        ("duration", "ad3c27", 18, 44): "DAL3182",
        ("vertical", "a29337", 18, 2): "SKW4097",
        ("broad", "abb1c2", 18, 1): "SWA3359",
    }
    hits, plots = [], {}
    output.mkdir(parents=True, exist_ok=True)
    for identifier, flight in arrivals.groupby("flight_id"):
        if not flight.utc.between(START, END).any():
            continue
        end_approach = flight.utc.max() - pd.Timedelta(seconds=45)
        spans = flight.loc[flight.utc.between(START, min(end_approach, END))].set_index(
            "utc"
        )
        if len(spans) < 10:
            continue
        known = events.loc[events.flight_id.eq(identifier)]
        for name, config in tests.items():
            for event in detect(spans, config):
                start, end = event["start_utc"], event["end_utc"]
                if (known.start_utc.lt(end) & known.end_utc.gt(start)).any():
                    continue
                interval = spans.loc[start:end]
                icao = interval.icao.iloc[0]
                label = flight.callsign.replace("", np.nan).mode()
                record = {
                    "test": name,
                    "icao": icao,
                    "callsign": label.iloc[0] if not label.empty else icao,
                    **event,
                    "altitude_spread_ft": np.ptp(interval.altitude_ft),
                    "closure_km": np.linalg.norm(
                        interval[["x", "y"]].iloc[-1].to_numpy()
                        - interval[["x", "y"]].iloc[0].to_numpy()
                    )
                    / 1000,
                }
                hits.append(record)
                key = (name, icao, start.hour, start.minute)
                if key in examples:
                    plots[examples[key]] = (flight, record)
    table = pd.DataFrame(hits).sort_values(["test", "start_utc"])
    for label, (flight, event) in plots.items():
        profile(flight, pd.Series(event), output / f"audit-{label.lower()}.png")
    table.to_csv(analysis / "loop-sensitivity.csv", index=False)
    print(table.groupby("test").size().to_string())
    print(
        pd.DataFrame([record for _, record in plots.values()])[
            [
                "callsign",
                "duration_s",
                "mean_altitude_ft",
                "altitude_spread_ft",
                "closure_km",
            ]
        ].to_string(index=False)
    )
    if len(plots) != len(examples):
        print("Review examples located:", ", ".join(sorted(plots)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path)
    parser.add_argument("--output", type=Path, default=HERE / "diagnostics")
    args = parser.parse_args()
    audit(args.analysis, args.output)


if __name__ == "__main__":
    main()
