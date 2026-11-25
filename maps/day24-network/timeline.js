const BASE_MINUTE = [0, 0, 45, 90, 105, 0];
const PERIOD_END = [0, 45, 90, 105, 120];

function timestampSeconds(event) {
  const [hours, minutes, seconds] = event.timestamp.split(':').map(Number);
  return hours * 3600 + minutes * 60 + seconds;
}

function timeBetween(previous, next) {
  if (!previous || previous.period !== next.period) return 1.25;
  return Math.max(.34, Math.min(1.16, .30 + Math.sqrt(
    Math.max(0, timestampSeconds(next) - timestampSeconds(previous))) * .050));
}

export function makeTimeline(events) {
  const entries = [];
  const marks = [];
  const scores = [0, 0];
  const penalties = [0, 0];
  const tally = [0, 0, 0];
  let cursor = 3;
  let previous;
  let lastShown = 0;
  for (const event of events) {
    cursor += .83 * timeBetween(previous, event);
    const special = event.messi && event.goal && event.kind === 'shot';
    const duration = special ? .54 : event.kind === 'shot' ? .38 :
      .44 + Math.min(1, Math.hypot((event.end?.[0] ?? 0) - (event.start?.[0] ?? 0),
        (event.end?.[1] ?? 0) - (event.start?.[1] ?? 0)) / 55) * .23;
    if (special) cursor = Math.max(cursor, lastShown + .74) + .44;
    const birth = cursor;
    const arrival = birth + duration;
    const entry = { ...event, birth, duration, arrival, special, scoreAfter: null };
    entries.push(entry);
    if (event.kind) {
      lastShown = arrival;
      if (special) cursor += 2.05;
    }
    if (event.scoreTeam !== null && event.goal) {
      (event.shootout ? penalties : scores)[event.scoreTeam]++;
      entry.scoreAfter = [...(event.shootout ? penalties : scores)];
    }
    if (event.kind === 'pass') {
      tally[0]++;
      tally[1] += Number(event.completed);
      tally[2] += Number(event.progressive);
    }
    marks.push({ entry, when: special ? arrival : birth, scores: [...scores],
      penalties: [...penalties], tally: [...tally] });
    previous = event;
  }
  // Keep score snapshots monotonic even when streaks briefly overlap.
  marks.sort((a, b) => a.when - b.when);
  const close = Math.max(cursor, lastShown) + .7;
  return { entries, marks, close, length: close + 6 };
}

export function stateAt(timeline, second) {
  let current;
  let announcement;
  let tally = [0, 0, 0];
  let scores = [0, 0];
  let penalties = [0, 0];
  for (const mark of timeline.marks) {
    const { entry } = mark;
    if (entry.birth <= second) current = entry;
    if (mark.when <= second) {
      ({ tally, scores, penalties } = mark);
    }
    if (entry.special && second >= entry.arrival && second < entry.birth + 1.94)
      announcement = entry;
  }
  return { current, tally, scores, penalties, announcement, finished: second >= timeline.close };
}

function clockString(value) {
  const whole = Math.floor(value);
  return `${String(Math.floor(whole / 60)).padStart(2, '0')}:${String(whole % 60).padStart(2, '0')}`;
}

export function matchClock(event) {
  if (!event) return ['First half', '00:00'];
  if (event.shootout) return ['Penalty shootout', clockString(timestampSeconds(event))];
  const absolute = BASE_MINUTE[event.period] * 60 + timestampSeconds(event);
  const normalEnd = PERIOD_END[event.period] * 60;
  const phase = ['','First half','Second half','Extra time · 1st','Extra time · 2nd'][event.period];
  return absolute > normalEnd
    ? [`${phase} · Stoppage`, `${PERIOD_END[event.period]}+${clockString(absolute - normalEnd)}`]
    : [phase, clockString(absolute)];
}

export function displayMinute(event) {
  const end = PERIOD_END[event.period];
  return !event.shootout && event.minute >= end
    ? `${end}+${event.minute + 1 - end}′` : `${event.minute + 1}′`;
}

// Played seconds remain monotonic across stoppage time. Period clocks restart at kickoff.
export function matchAxis(timeline) {
  const periods = [0, 1, 2, 3, 4, 5];
  const events = timeline.entries;
  const durations = periods.map((period) => Math.max(0,
    ...events.filter((entry) => entry.period === period).map(timestampSeconds)));
  const starts = periods.map((period) => durations.slice(0, period).reduce((sum, v) => sum + v, 0));
  const total = starts[5] + durations[5];
  const played = (event) => starts[event.period] + timestampSeconds(event);
  const anchors = [{ time: 3, place: 0 }, ...events.map((entry) => ({
    time: entry.special ? entry.arrival : entry.birth, place: played(entry),
  })), { time: timeline.close, place: total }];

  function interpolate(value, origin, destination) {
    let left = anchors[0];
    for (const right of anchors.slice(1)) {
      if (value <= right[origin]) {
        const span = right[origin] - left[origin];
        const fraction = span ? Math.max(0, (value - left[origin]) / span) : 1;
        return left[destination] + (right[destination] - left[destination]) * fraction;
      }
      left = right;
    }
    return left[destination];
  }

  return {
    total, played,
    elapsedAt: (place) => place >= total ? timeline.length : interpolate(place, 'place', 'time'),
    positionAt: (elapsed) => interpolate(elapsed, 'time', 'place'),
    ticks: [[0, '0′'], [45 * 60, '45′'], [starts[2] + 45 * 60, '90′'],
      [starts[4] + 15 * 60, '120′'], [starts[5], 'PK']],
  };
}
