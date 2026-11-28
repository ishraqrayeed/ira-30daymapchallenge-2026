"""Screen recorded track geometry for sustained, closed, near-level turns."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from shapely.geometry import LineString


@dataclass(frozen=True)
class Thresholds:
    minimum_seconds: int = 105
    maximum_seconds: int = 540
    max_gap_seconds: int = 35
    step_seconds: int = 10
    minimum_rotation: float = 315
    maximum_rotation: float = 405
    minimum_consistency: float = 0.86
    maximum_closure_m: float = 3200
    maximum_closure_fraction: float = 0.16
    maximum_altitude_spread_ft: float = 1300
    maximum_combined_spread_ft: float = 2500
    maximum_junction_seconds: float = 120
    maximum_intercircuit_gap_seconds: float = 30
    minimum_speed_kt: float = 130
    maximum_speed_kt: float = 420
    minimum_altitude_ft: float = 3000
    maximum_altitude_ft: float = 30000


def detect(frame, thresholds=Thresholds()):
    """Yield nonduplicate candidate intervals. Uniform samples serve only the detector."""
    t = thresholds
    elapsed = (frame.index - frame.index[0]).total_seconds().to_numpy()
    split_at = np.flatnonzero(np.diff(elapsed) > t.max_gap_seconds) + 1
    for block in np.split(np.arange(len(frame)), split_at):
        measured = elapsed[block]
        clock = np.arange(measured[0], measured[-1] + 0.001, t.step_seconds)
        if len(clock) < 2:
            continue
        xy = np.column_stack(
            [
                np.interp(clock, measured, frame[col].to_numpy()[block])
                for col in ("x", "y")
            ]
        )
        altitude = np.interp(clock, measured, frame.altitude_ft.to_numpy()[block])
        steps = np.diff(xy, axis=0)
        distance = np.r_[0, np.cumsum(np.linalg.norm(steps, axis=1))]
        theta = np.unwrap(np.arctan2(steps[:, 0], steps[:, 1]))
        increments = np.abs(np.diff(theta))
        turning = np.r_[0, np.cumsum(increments)]
        windows = []
        for length in range(
            int(np.ceil(t.minimum_seconds / t.step_seconds)),
            t.maximum_seconds // t.step_seconds + 1,
        ):
            if length >= len(xy):
                break
            travel = distance[length:] - distance[:-length]
            rotation = np.degrees(theta[length - 1 :] - theta[: 1 - length])
            total = np.degrees(turning[length - 1 :] - turning[: 1 - length])
            consistency = np.abs(rotation) / np.maximum(total, 1)
            closure = np.linalg.norm(xy[length:] - xy[:-length], axis=1)
            speed = travel / (length * t.step_seconds) / 0.514444
            for i in np.flatnonzero(
                (np.abs(rotation) >= t.minimum_rotation)
                & (np.abs(rotation) <= t.maximum_rotation)
                & (consistency >= t.minimum_consistency)
                & (
                    closure
                    <= np.minimum(
                        t.maximum_closure_m, travel * t.maximum_closure_fraction
                    )
                )
                & (speed >= t.minimum_speed_kt)
                & (speed <= t.maximum_speed_kt)
            ):
                j = i + length
                heights = altitude[i : j + 1]
                spread = np.ptp(heights)
                if (
                    spread > t.maximum_altitude_spread_ft
                    or heights.min() < t.minimum_altitude_ft
                    or heights.max() > t.maximum_altitude_ft
                ):
                    continue
                score = (
                    0.35 * (1 - closure[i] / t.maximum_closure_m)
                    + 0.35 * consistency[i]
                    + 0.20 * (1 - spread / t.maximum_altitude_spread_ft)
                    + 0.10 * (1 - abs(abs(rotation[i]) - 360) / 45)
                )
                windows.append((score, i, j, rotation[i]))
        chosen = []
        for score, i, j, turn in sorted(windows, reverse=True):
            if any(
                min(j, right) - max(i, left) > 0.25 * min(j - i, right - left)
                for _, left, right, _ in chosen
            ):
                continue
            chosen.append((score, i, j, turn))
        merged = []
        for score, i, j, turn in sorted(chosen, key=lambda row: row[1]):
            if merged:
                previous = merged[-1]
                start = previous[1]
                span = np.ptp(xy[start : j + 1], axis=0)
                local_span = max(
                    np.linalg.norm(np.ptp(xy[start : previous[2] + 1], axis=0)),
                    np.linalg.norm(np.ptp(xy[i : j + 1], axis=0)),
                )
                if (
                    -t.maximum_junction_seconds
                    <= (i - previous[2]) * t.step_seconds
                    <= t.maximum_intercircuit_gap_seconds
                    and np.sign(turn) == np.sign(previous[3])
                    and np.linalg.norm(span) <= 1.3 * local_span
                    and np.ptp(altitude[start : j + 1]) <= t.maximum_combined_spread_ft
                ):
                    merged_turn = np.degrees(theta[j - 1] - theta[start])
                    merged[-1] = (max(score, previous[0]), start, j, merged_turn)
                    continue
                if i < previous[2]:
                    if score > previous[0]:
                        merged[-1] = (score, i, j, turn)
                    continue
            merged.append((score, i, j, turn))
        for score, i, j, turn in merged:
            start = frame.index[0] + pd.Timedelta(seconds=clock[i])
            end = frame.index[0] + pd.Timedelta(seconds=clock[j])
            observed = frame.loc[start:end]
            if len(observed) < 10:
                continue
            line = LineString(observed[["x", "y"]].to_numpy())
            center = line.centroid
            delta = observed.index.to_series().diff().dt.total_seconds().to_numpy()[1:]
            yield dict(
                start_utc=observed.index[0],
                end_utc=observed.index[-1],
                duration_s=float(delta.sum()),
                distance_km=line.length / 1000,
                mean_altitude_ft=float(
                    np.average(
                        (
                            observed.altitude_ft.to_numpy()[:-1]
                            + observed.altitude_ft.to_numpy()[1:]
                        )
                        / 2,
                        weights=delta,
                    )
                ),
                mean_speed_kt=line.length / delta.sum() / 0.514444,
                center_x=center.x,
                center_y=center.y,
                circuits=round(abs(turn) / 360, 1),
                direction="right" if turn > 0 else "left",
                score=round(score, 3),
                confidence="strong geometry" if score >= 0.78 else "possible",
            )
