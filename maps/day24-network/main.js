import { createScene } from './scene.js';
import { loadEvents } from './data.js';
import { displayMinute, makeTimeline, matchAxis, matchClock, stateAt } from './timeline.js';

const query = new URLSearchParams(location.search);
const poster = query.has('poster');
const capture = query.has('capture');
const motion = matchMedia('(prefers-reduced-motion: reduce)');
const $ = (selector) => document.querySelector(selector);
const host = $('#canvas');
const stats = $('.stats');
const values = [...stats.querySelectorAll('dd')];
const transport = $('.transport');
const message = $('.message');
const heading = $('.heading');
const fallback = $('.fallback');
const play = $('#play');
const seek = $('#seek');
const scoreboard = $('.scoreboard');
const connections = $('.connections');
const announcement = $('.announcement');
const tooltip = $('#tooltip');
document.body.classList.toggle('poster', poster);
document.body.classList.toggle('capture', capture);

function replaceText(element, text) {
  const value = String(text);
  if (element.textContent !== value) element.textContent = value;
}

function showStats([attempts, completed, progressive]) {
  const rate = attempts ? ((100 * completed) / attempts).toFixed(1) : '0.0';
  [attempts, completed, `${rate}%`, progressive].forEach((value, i) => replaceText(values[i], value));
}

function showConnections(summary) {
  const top = summary.connections.slice(0, 5);
  const list = $('#recipients');
  for (const entry of top) {
    const item = document.createElement('li');
    const name = document.createElement('span');
    const count = document.createElement('span');
    const bar = document.createElement('b');
    name.textContent = entry.surname;
    count.textContent = entry.count;
    bar.setAttribute('aria-hidden', 'true');
    bar.style.setProperty('--share', `${100 * entry.count / top[0].count}%`);
    item.append(name, count, bar);
    list.append(item);
  }
}

function hover(event, x, y) {
  tooltip.hidden = !event;
  if (!event) return;
  const header = document.createElement('strong');
  header.textContent = `${displayMinute(event)} · ${event.kind === 'shot' ? event.outcome : event.recipient || 'Recipient unrecorded'}`;
  const detail = document.createElement('span');
  if (event.kind === 'pass') {
    const length = Number.isFinite(event.length) ? `${event.length.toFixed(1)} yd · ` : '';
    detail.textContent = `${length}${event.outcome} · ${event.progressive ? 'Progressive' : 'Non-progressive'}`;
  } else {
    detail.textContent = 'Shot';
  }
  tooltip.replaceChildren(header, detail);
  const left = Math.max(12, Math.min(host.clientWidth - tooltip.offsetWidth - 12, x + 13));
  const top = y + 14 + tooltip.offsetHeight < host.clientHeight ? y + 14 : y - tooltip.offsetHeight - 10;
  tooltip.style.transform = `translate(${left}px, ${top}px)`;
}

function addTick(place, label, total, goal = false) {
  const tick = document.createElement('span');
  tick.classList.toggle('goal-tick', goal);
  tick.classList.toggle('shootout-tick', label === 'PK');
  tick.style.left = `${100 * place / total}%`;
  tick.textContent = label;
  $('.time-ticks').append(tick);
}

function showFallback(text, report) {
  message.textContent = text;
  message.hidden = false;
  fallback.src = './poster.png';
  fallback.hidden = false;
  host.hidden = true;
  transport.hidden = true;
  heading.style.opacity = 1;
  connections.hidden = true;
  scoreboard.hidden = true;
  announcement.hidden = true;
  tooltip.hidden = true;
  if (report) {
    const { attempted, completed, progressive } = report.summary;
    showStats([attempted, completed, progressive]);
    stats.hidden = false;
  }
}

async function start() {
  let report;
  let events;
  try {
    message.textContent = 'Loading match events from StatsBomb…';
    message.hidden = false;
    ({ events } = await loadEvents((data) => { report = data; }));
    message.hidden = true;
    showConnections(report.summary);
    const { attempted, completed, completion_pct, progressive } = report.summary;
    $('#description').append(` The final totals are ${attempted} passes attempted, ${completed} completed, ${completion_pct}% completion, ${progressive} progressive passes, and ${report.shots.match} shots including ${report.shots.goals} goals.`);
  } catch (error) {
    console.error(error);
    showFallback('The StatsBomb match events could not be loaded. Showing the finished poster.', report);
    return;
  }

  const timeline = makeTimeline(events);
  const axis = matchAxis(timeline);
  for (const [place, label] of axis.ticks) addTick(place, label, axis.total);
  for (const event of timeline.entries.filter((entry) => entry.special && !entry.shootout)) {
    addTick(axis.played(event), displayMinute(event), axis.total, true);
  }
  const tracks = timeline.entries.filter((entry) => entry.kind);
  let view;
  let frame = 0;
  let dirty = true;
  let running = true;
  const invalidate = () => { dirty = true; };

  function loseWebGL(event) {
    event.preventDefault();
    running = false;
    cancelAnimationFrame(frame);
    view?.dispose();
    showFallback('The 3D view is unavailable. Showing the finished poster.', report);
  }
  try {
    view = createScene(host, tracks, poster, capture, loseWebGL, invalidate, hover);
  } catch (error) {
    console.warn(error);
    showFallback('WebGL is unavailable. Showing the finished poster.', report);
    return;
  }

  let elapsed = (poster || motion.matches) ? timeline.length : 0;
  let playing = !poster && !capture && !motion.matches;
  let prior = null;
  let speed = 1;
  const scoreText = [$('#arg-score'), $('#fra-score')];
  const phaseText = $('#phase');
  const clockText = $('#clock');
  const goalTitle = $('#goal-title');
  const goalLine = $('#goal-line');

  function render() {
    const state = stateAt(timeline, elapsed);
    const special = tracks.find((entry) => entry.special &&
      elapsed >= entry.birth - .35 && elapsed < entry.birth + 1.94);
    view.render(elapsed, special);
    dirty = false;
    const intro = Math.min(1, Math.max(0, (elapsed - .18) / 1.8));
    heading.style.opacity = intro;
    scoreboard.style.opacity = intro;
    showStats(state.tally);
    connections.style.opacity = Math.min(1, Math.max(0, (elapsed - timeline.close) / 1.1));

    state.scores.forEach((score, i) => replaceText(scoreText[i], score));
    if (state.finished) {
      replaceText(phaseText, '');
      replaceText(clockText, `Argentina wins ${report.match.penalties.join('–')} on penalties`);
    } else {
      const [phase, clock] = matchClock(state.current);
      replaceText(phaseText, state.current?.shootout ? phase : `${phase} · ${clock}`);
      replaceText(clockText, state.current?.shootout ? `Kicks ${state.penalties.join('–')} · ${clock}` : '');
    }
    const goal = state.announcement;
    announcement.hidden = !goal;
    if (goal) {
      replaceText(goalTitle, goal.shootout ? 'Shootout · Messi scores' : 'Goal — Messi');
      replaceText(goalLine, `${goal.shootout ? 'Penalties' : displayMinute(goal)} · Argentina ${goal.scoreAfter.join('–')} France`);
    }
    const played = axis.positionAt(elapsed);
    seek.value = played;
    $('.time-rail').style.setProperty('--played', `${100 * played / axis.total}%`);
    seek.setAttribute('aria-valuetext', state.finished ? 'Final result' : matchClock(state.current).join(', '));
  }

  function setPlaying(state) {
    playing = state;
    play.textContent = state ? 'Pause' : 'Play';
    invalidate();
  }

  function tick(now) {
    const delta = prior === null ? 0 : (now - prior) / 1000;
    prior = now;
    if (playing) {
      elapsed = Math.min(timeline.length, elapsed + delta * speed);
      if (elapsed >= timeline.length) setPlaying(false);
    }
    if (playing || dirty) render();
    if (running) frame = requestAnimationFrame(tick);
  }

  stats.hidden = false;
  scoreboard.hidden = false;
  connections.hidden = false;
  seek.max = Math.ceil(axis.total);
  transport.hidden = poster;
  if (!poster && !capture) {
    setPlaying(playing);
    play.addEventListener('click', () => {
      if (!playing && elapsed >= timeline.length) elapsed = 0;
      setPlaying(!playing);
    });
    $('#replay').addEventListener('click', () => {
      elapsed = 0;
      view.reset();
      setPlaying(true);
    });
    $('#reset').addEventListener('click', () => { view.reset(); invalidate(); });
    $('#speed').addEventListener('change', (event) => { speed = Number(event.target.value); });
    seek.addEventListener('input', () => {
      elapsed = axis.elapsedAt(Number(seek.value));
      view.clearHover();
      setPlaying(false);
      render();
    });
    document.addEventListener('visibilitychange', () => { prior = null; });
    motion.addEventListener('change', () => {
      if (motion.matches) {
        elapsed = timeline.length;
        view.reset();
        setPlaying(false);
      }
    });
  }

  render();
  await document.fonts.ready;
  await $('.source img').decode();
  await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  if (capture) {
    window.day24Capture = {
      duration: timeline.length,
      closing: timeline.close,
      checkpoints: timeline.entries.filter((entry) => entry.special || entry.scoreAfter || entry.matchEnd)
        .map((entry) => ({ birth: entry.birth, arrival: entry.arrival, period: entry.period,
          minute: entry.minute, special: entry.special, scoreAfter: entry.scoreAfter })),
      draw(second) {
        elapsed = Math.min(timeline.length, Math.max(0, second));
        render();
      },
    };
  }
  if (poster || capture) {
    render();
    document.documentElement.dataset.poster = 'ready';
  }
  if (running && !capture) {
    frame = requestAnimationFrame(tick);
  }
}

start();
