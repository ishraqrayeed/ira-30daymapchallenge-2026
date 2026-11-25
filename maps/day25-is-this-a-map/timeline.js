// Screen seconds to simulated London minutes. Expand the four magical
// departures into short holds so an instantaneous transition can be read.
let knots = [];
export function configureTimeline(values) {
  knots = values;
}
export const displayMinute = (seconds) => {
  const stop = knots.findIndex(([second]) => second > seconds);
  if (stop < 0) return 1439;
  if (stop === 0) return 0;
  const [a, ma] = knots[stop - 1];
  const [b, mb] = knots[stop];
  return ma + (mb - ma) * (seconds - a) / (b - a);
};
export function screenTime(minute) {
  const stop = knots.findIndex(([, value]) => value > minute);
  if (stop < 0) return knots.at(-2)[0];
  if (stop === 0) return 0;
  const [a, ma] = knots[stop - 1];
  const [b, mb] = knots[stop];
  return a + (b - a) * (minute - ma) / (mb - ma);
}
export const lastFrame = (frames, minute) => {
  let low = 0;
  let high = frames.length - 1;
  while (low < high) {
    const mid = Math.ceil((low + high) / 2);
    if (frames[mid][0] <= minute) low = mid;
    else high = mid - 1;
  }
  return low;
};
export function sample(frames, minute) {
  const index = lastFrame(frames, minute);
  const [start, category, place, position, mode, origin, target] = frames[index];
  const next = frames[index + 1];
  const mix = next && position && next[3] && next[0] === start + 1
    ? Math.max(0, Math.min(1, minute - start)) : 0;
  const point = mix ? position.map((coordinate, axis) => coordinate + (next[3][axis] - coordinate) * mix) : position;
  return {start, category, place, point, mode, origin, target};
}
export const smooth = (t) => {
  const x = Math.max(0, Math.min(1, t));
  return x*x*(3-2*x) + .025 * Math.sin(Math.PI*x) * Math.sin(2*Math.PI*x);
};
