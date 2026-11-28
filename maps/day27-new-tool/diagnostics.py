"""Draw the arrival population and recorded profiles for visual validation."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.ticker import MultipleLocator
import numpy as np
import pandas as pd

from analyze import read_runways

BLUE = "#52799B"
DARK = "#0C2340"
RED = "#a84324"


def lines(frame, gap_s=35):
    gaps = frame.utc.diff().dt.total_seconds().gt(gap_s).cumsum()
    return [
        part[["x", "y"]].to_numpy() / 1000
        for _, part in frame.groupby(gaps)
        if len(part) > 1
    ]


def overview(arrivals, events, radius, output):
    fig, ax = plt.subplots(figsize=(9, 9), layout="constrained")
    all_lines = [
        line for _, flight in arrivals.groupby("flight_id") for line in lines(flight)
    ]
    ax.add_collection(LineCollection(all_lines, color=BLUE, linewidth=0.65, alpha=0.23))
    for event in events.itertuples():
        flight = arrivals.loc[arrivals.flight_id.eq(event.flight_id)]
        points = flight.loc[flight.utc.between(event.start_utc, event.end_utc)]
        ax.add_collection(
            LineCollection(lines(points), color=RED, linewidth=1.55, alpha=0.74)
        )
    for runway in read_runways():
        x, y = np.asarray(runway.coords).T / 1000
        ax.plot(x, y, color=DARK, linewidth=1.2)
    ax.annotate(
        "ATL",
        (0, 0),
        xytext=(6, 6),
        textcoords="offset points",
        color=DARK,
        weight="bold",
    )
    ax.add_patch(
        plt.Circle((0, 0), radius, fill=False, color=BLUE, linestyle="--", lw=0.7)
    )
    ax.set(
        xlim=(-radius - 8, radius + 8),
        ylim=(-radius - 8, radius + 8),
        aspect="equal",
        xlabel="East of ATL (km)",
        ylabel="North of ATL (km)",
    )
    ax.xaxis.set_major_locator(MultipleLocator(50))
    ax.yaxis.set_major_locator(MultipleLocator(50))
    ax.grid(alpha=0.18)
    ax.set_title(
        f"{arrivals.flight_id.nunique()} likely ATL arrivals  /  {len(events)} suspected holding events",
        loc="left",
        fontweight="bold",
        pad=18,
    )
    when = arrivals.utc.min().strftime("%d %b %Y")
    ax.text(
        0,
        1.006,
        f"{when} UTC  ·  ADSB.lol via ADSB.exposed  ·  orange shows flagged intervals",
        transform=ax.transAxes,
        fontsize=9,
    )
    fig.savefig(output / f"arrivals-{radius}km.png", dpi=160)
    plt.close(fig)


def profile(flight, event, output):
    context = flight.loc[
        flight.utc.between(
            event.start_utc - pd.Timedelta(minutes=3),
            event.end_utc + pd.Timedelta(minutes=3),
        )
    ].copy()
    points = context.loc[context.utc.between(event.start_utc, event.end_utc)]
    context["minutes"] = (context.utc - event.start_utc).dt.total_seconds() / 60
    fig = plt.figure(figsize=(10, 5), layout="constrained")
    grid = fig.add_gridspec(3, 2, width_ratios=[1, 1])
    plan = fig.add_subplot(grid[:, 0])
    plan.add_collection(
        LineCollection(lines(context), color=BLUE, linewidth=1.25, alpha=0.5)
    )
    plan.add_collection(LineCollection(lines(points), color=RED, linewidth=2))
    plan.scatter(
        points.x.iloc[[0, -1]] / 1000,
        points.y.iloc[[0, -1]] / 1000,
        s=[50, 15],
        color=RED,
        zorder=2,
    )
    plan.autoscale()
    plan.set(aspect="equal", xlabel="East of ATL (km)", ylabel="North of ATL (km)")
    first = None
    for i, (field, label) in enumerate(
        [
            ("altitude_ft", "Altitude (ft)"),
            ("derived_track", "Course (° grid)"),
            ("derived_mps", "Speed (kt)"),
        ]
    ):
        ax = fig.add_subplot(grid[i, 1], sharex=first)
        if first is None:
            first = ax
        ax.axvspan(0, event.duration_s / 60, color=RED, alpha=0.12)
        for _, chunk in context.groupby(
            context.utc.diff().dt.total_seconds().gt(35).cumsum()
        ):
            values = chunk[field] / (0.514444 if field == "derived_mps" else 1)
            points_only = field == "derived_track"
            ax.plot(
                chunk.minutes,
                values,
                "." if points_only else "-",
                color=DARK,
                lw=1,
                ms=2,
            )
        ax.set_ylabel(label)
        ax.grid(alpha=0.15)
        if i < 2:
            ax.tick_params(labelbottom=False)
        else:
            ax.set_xlabel("Minutes since candidate start")
    fig.suptitle(
        f"{event.callsign or event.icao}   {event.start_utc:%H:%M:%S} UTC"
        f"   ·   {event.duration_s/60:.1f} min   ·   {event.circuits:.1f} estimated circuits",
        x=0.02,
        ha="left",
        weight="bold",
    )
    fig.savefig(output, dpi=145)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path)
    parser.add_argument(
        "--output", type=Path, default=Path(__file__).with_name("diagnostics")
    )
    parser.add_argument("--profiles", type=int, default=12)
    args = parser.parse_args()
    arrivals = pd.read_parquet(args.analysis / "arrivals.parquet")
    events = pd.read_csv(
        args.analysis / "events.csv", parse_dates=["start_utc", "end_utc"]
    )
    args.output.mkdir(exist_ok=True, parents=True)
    radius = int(args.analysis.name.rsplit("-r", 1)[-1])
    overview(arrivals, events, radius, args.output)
    for i, event in enumerate(events.head(args.profiles).itertuples(), 1):
        flight = arrivals.loc[arrivals.flight_id.eq(event.flight_id)]
        profile(flight, event, args.output / f"event-{i:02d}-{event.icao}.png")


if __name__ == "__main__":
    main()
