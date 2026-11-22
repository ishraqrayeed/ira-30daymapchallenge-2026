import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fleetAt, positionAt, timeLabel } from "../maps/day21-openstreetmap/replay.mjs";

const replay = JSON.parse(readFileSync(
  new URL("../maps/day21-openstreetmap/assets/replay.json", import.meta.url),
));

// Winter weekday reference rows. Times follow the published stop order with
// skipped stops omitted. GTFS uses an identical arrival and departure at each.
const reference = new Map([
  [305, ["06:06", "06:09"]],
  [987, ["06:22", "06:34", "06:49", "06:56", "07:02", "07:10", "07:14"]],
  [1008, ["06:03", "06:09", "06:17", "06:23", "06:30", "06:44", "06:54"]],
  [1478, ["06:27", "06:35", "06:47", "06:56", "06:59"]],
  [1479, ["06:39", "06:47", "06:57", "07:07", "07:11"]],
  [1646, ["06:14", "06:20", "06:29", "06:42", "06:46"]],
  [1647, ["06:26", "06:34", "06:43", "06:54", "06:58"]],
  [2180, ["10:21", "10:29", "10:40", "10:48", "10:56", "11:04", "11:08"]],
  [2211, ["10:22", "10:30", "10:38", "10:46", "10:55", "11:06", "11:10"]],
]);
for (const [id, times] of reference) {
  const [, , arrivals, departures] = replay.trips.find((row) => row[0] === id);
  const expected = times.map((value) => {
    const [hour, minute] = value.split(":").map(Number);
    return hour * 3600 + minute * 60;
  });
  assert.deepEqual(arrivals, expected);
  assert.deepEqual(departures, expected);
}

const morning = fleetAt(replay, replay.initial);
assert.equal(morning.filter((boat) => boat.route === "ER").length, 6);
assert.equal(morning.filter((boat) => boat.route === "AS").length, 3);
assert.equal(fleetAt(replay, replay.start - 1).length, 0);
assert.equal(fleetAt(replay, replay.start).length, 1);
assert.equal(fleetAt(replay, replay.end).length, 0);
for (const pattern of replay.patterns) {
  assert.equal(pattern.legs.length, pattern.stops.length - 1);
  for (const [index, path] of pattern.legs.entries()) {
    assert.ok(path.every((vertex, i) => i === 0 || vertex[2] >= path[i - 1][2]));
    if (index) assert.deepEqual(path[0].slice(0,2), pattern.legs[index - 1].at(-1).slice(0,2));
  }
  if (pattern.route !== "ER" || pattern.stops.length === 2 || pattern.direction !== 1) continue;
  const reverse = replay.patterns.find((p) => p.name === pattern.name && p.direction === 0);
  assert.deepEqual(pattern.stops, reverse.stops.toReversed());
  assert.deepEqual(pattern.legs[0][0].slice(0,2), reverse.legs.at(-1).at(-1).slice(0,2));
}

const synthetic = {
  patterns: [{route: "ER", legs: [
    [[0, 0, 0], [0, 1, 100], [0, 3, 300]],
    [[0, 3, 0], [1, 3, 100]],
  ]}],
  trips: [[1, 0, [86390, 86420, 86490], [86390, 86440, 86490]]],
};
assert.deepEqual(positionAt(synthetic.patterns[0].legs[0], 200), [0, 2]);
assert.deepEqual(fleetAt(synthetic, 86389), []);
assert.deepEqual(fleetAt(synthetic, 86410)[0].position, [0, 2]);
assert.equal(fleetAt(synthetic, 86420)[0].moving, false);
assert.deepEqual(fleetAt(synthetic, 86439)[0].position.slice(0,2), [0, 3]);
assert.equal(fleetAt(synthetic, 86440)[0].moving, true);
assert.deepEqual(fleetAt(synthetic, 86465)[0].position, [0.5, 3]);
assert.deepEqual(fleetAt(synthetic, 86490), []);
assert.equal(timeLabel(86465), "12:01 AM +1d");
console.log("Ferry timetable, geometry continuity, and replay checks passed.");
