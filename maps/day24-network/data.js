const eventRoot = 'https://raw.githubusercontent.com/hudl/open-data';

async function readJson(url, signal) {
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error(`HTTP ${response.status} at ${url}`);
  return response.json();
}

function project(point) {
  const [x, y] = point;
  if (!Number.isFinite(x) || !Number.isFinite(y) || x < 0 || x > 120 || y < 0 || y > 80)
    throw new Error('Invalid StatsBomb event endpoint');
  return [(x - 60) * (105 / 120), (y - 40) * (68 / 80)];
}

function goalDistance([x, z]) {
  return Math.hypot(52.5 - x, z);
}

export async function loadEvents(onSummary) {
  const request = new AbortController();
  const timeout = setTimeout(() => request.abort(), 24000);
  try {
    const report = await readJson('./data/validation.json', request.signal);
    if (report.passed !== true || report.match.date !== '2022-12-18' ||
        report.match.stage !== 'Final' || !/^[0-9a-f]{40}$/.test(report.revision))
      throw new Error('Invalid final match manifest');
    onSummary(report);
    const raw = await readJson(
      `${eventRoot}/${report.revision}/data/events/${report.match.match_id}.json`, request.signal);
    const events = [];
    for (const event of raw) {
      const pass = event.type.id === 30;
      const shot = event.type.name === 'Shot';
      const messi = event.player?.id === report.player_id && event.team.id === report.team_id;
      const shootout = event.period === 5;
      const goal = shot && event.shot.outcome.name === 'Goal';
      const scoreTeam = (goal || (shot && shootout)) ? (event.team.id === report.team_id ? 0 : 1) : null;
      const matchEnd = !shootout && event.type.name === 'Half End';
      if (!(messi && ((pass && !shootout) || shot)) && scoreTeam === null && !matchEnd) continue;
      if (matchEnd && events.at(-1)?.period === event.period && events.at(-1)?.matchEnd) continue;
      const row = {
        period: event.period, timestamp: event.timestamp, minute: event.minute, second: event.second,
        index: event.index, shootout, scoreTeam, goal, messi, matchEnd,
      };
      if (messi && (pass || shot)) {
        const action = pass ? event.pass : event.shot;
        const start = project(event.location);
        const end = project(action.end_location);
        const completed = pass && !Object.hasOwn(action, 'outcome');
        const progressive = completed && goalDistance(start) - goalDistance(end) >= 10;
        const assist = Boolean(pass && (action.shot_assist || action.goal_assist));
        row.kind = pass ? 'pass' : 'shot';
        row.category = shot ? (goal ? 5 : 4) : !completed ? 0 : assist ? 3 : progressive ? 2 : 1;
        Object.assign(row, { start, end, completed, progressive, assist,
          recipient: action.recipient?.name, recipientId: action.recipient?.id,
          length: action.length, outcome: action.outcome?.name || (pass ? 'Completed' : 'Unknown') });
      }
      events.push(row);
    }
    events.sort((a, b) => a.period - b.period || a.timestamp.localeCompare(b.timestamp) || a.index - b.index);
    const passes = events.filter((row) => row.kind === 'pass');
    const shots = events.filter((row) => row.kind === 'shot');
    const counts = new Map();
    for (const pass of passes) {
      if (pass.completed) counts.set(pass.recipientId, (counts.get(pass.recipientId) ?? 0) + 1);
    }
    const { summary } = report;
    if (passes.length !== summary.attempted || passes.filter((p) => p.completed).length !== summary.completed ||
        passes.filter((p) => p.progressive).length !== summary.progressive ||
        counts.size !== summary.connections.length ||
        summary.connections.some((row) => counts.get(row.player_id) !== row.count) ||
        shots.filter((s) => !s.shootout).length !== report.shots.match ||
        shots.filter((s) => !s.shootout && s.goal).length !== report.shots.goals ||
        shots.filter((s) => s.shootout).length !== report.shots.shootout ||
        !report.score_events.every((goal) => events.some((row) => row.index === goal.event_index && row.goal === goal.goal)))
      throw new Error('StatsBomb events disagree with the verified match report');
    return { events, report };
  } finally {
    clearTimeout(timeout);
    request.abort();
  }
}
