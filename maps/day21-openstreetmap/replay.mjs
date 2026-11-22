export const PLAYBACK_RATE = 600;

export function timeLabel(seconds) {
  const minute = Math.floor(seconds / 60);
  const hour = Math.floor(minute / 60) % 24;
  const clock = `${hour % 12 || 12}:${String(minute % 60).padStart(2, "0")} ${hour < 12 ? "AM" : "PM"}`;
  const day = Math.floor(seconds / 86400);
  return day ? `${clock} +${day}d` : clock;
}

export function positionAt(path, metres) {
  if (metres <= 0) return path[0];
  if (metres >= path.at(-1)[2]) return path.at(-1);
  let lo = 0;
  let hi = path.length - 1;
  while (hi - lo > 1) {
    const mid = Math.floor((lo + hi) / 2);
    if (path[mid][2] > metres) hi = mid;
    else lo = mid;
  }
  const [x0, y0, start] = path[lo];
  const [x1, y1, end] = path[hi];
  const ratio = (metres - start) / (end - start);
  return [x0 + ratio * (x1 - x0), y0 + ratio * (y1 - y0)];
}

export function fleetAt(replay, time) {
  const fleet = [];
  for (const [id, index, arrivals, departures] of replay.trips) {
    if (time < departures[0] || time >= arrivals.at(-1)) continue;
    const pattern = replay.patterns[index];
    let stop = 0;
    while (time >= arrivals[stop + 1]) stop += 1;
    const path = pattern.legs[stop];
    const moving = time >= departures[stop];
    const fraction = moving ? (time - departures[stop]) / (arrivals[stop + 1] - departures[stop]) : 0;
    const metres = path.at(-1)[2] * fraction;
    fleet.push({ id, route: pattern.route, moving, path, metres, position: positionAt(path, metres) });
  }
  return fleet;
}
