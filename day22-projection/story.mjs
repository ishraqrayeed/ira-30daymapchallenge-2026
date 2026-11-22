const W = 1000;
const H = 600;
const PACIFIC = 160;
const REVEAL = [171, 53];
const colors = { ocean: '#BBDCE8', land: '#F4E9CF', russia: '#E97764' };
const sphere = { type: 'Sphere' };
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const book = document.querySelector('.book');
const title = document.querySelector('#title');
const caption = document.querySelector('#caption');
const flat = document.querySelector('#flat');
const ink = document.querySelector('#ink');
const host = document.querySelector('#globe');
const advance = document.querySelector('#advance');
const replay = document.querySelector('#replay');
const message = document.querySelector('#message');

let geography;
let globe;
let globeAttempted = false;
let scene = 'discovery';
let busy = false;
let view = REVEAL.slice();
let drag;

function mercator(meridian) {
  const projection = d3.geoMercator().rotate([-meridian, 0]).scale(W / (2 * Math.PI))
    .translate([W / 2, 0]).precision(.25);
  const top = projection([meridian, 80])[1];
  const bottom = projection([meridian, -60])[1];
  return projection.translate([W / 2, (H - top - bottom) / 2]).clipExtent([[0, 0], [W, H]]);
}

function paint(svg, projection, features) {
  const path = d3.geoPath(projection);
  svg.querySelectorAll('path').forEach((element, i) => element.setAttribute('d', path(features[i])));
}

function drawFlat(meridian) {
  paint(flat, mercator(meridian), [sphere, geography.land, geography.russia]);
  flat.setAttribute('aria-label', meridian
    ? 'Pacific-centered Mercator map with Russia together in coral'
    : 'Greenwich-centered Mercator map with Russia in coral at both edges');
}

function svgGlobe() {
  const svg = document.createElementNS(flat.namespaceURI, 'svg');
  svg.setAttribute('viewBox', flat.getAttribute('viewBox'));
  svg.setAttribute('aria-hidden', 'true');
  for (const color of Object.values(colors)) {
    const path = document.createElementNS(flat.namespaceURI, 'path');
    path.setAttribute('fill', color);
    svg.append(path);
  }
  host.replaceChildren(svg);
  return {
    orthographic: true,
    draw(fold, meridian, longitude, latitude) {
      const projection = d3.geoOrthographic().rotate([-longitude, -latitude])
        .translate([W / 2, H / 2]).scale(261).precision(.35);
      paint(svg, projection, [sphere, geography.land, geography.russia]);
    }
  };
}

const threeModule = import('./globe.mjs').catch(() => null);

async function prepareGlobe() {
  if (globeAttempted) return;
  globeAttempted = true;
  const module = await threeModule;
  try {
    if (module) globe = module.createGlobe(host, geography, colors);
  } catch {
    // The orthographic view keeps the story interactive when WebGL is unavailable.
  }
  if (!globe) globe = svgGlobe();
}

function animate(duration, draw) {
  if (reducedMotion.matches) {
    draw(1);
    return Promise.resolve();
  }
  return new Promise(resolve => {
    const start = performance.now();
    function frame(now) {
      const t = reducedMotion.matches ? 1 : Math.min((now - start) / duration, 1);
      draw(t * t * (3 - 2 * t));
      if (t < 1) requestAnimationFrame(frame);
      else resolve();
    }
    requestAnimationFrame(frame);
  });
}

function showScene(next, moveFocus = true) {
  scene = next;
  book.dataset.scene = next;
  ink.toggleAttribute('hidden', next !== 'discovery');
  host.hidden = next !== 'globe';
  flat.toggleAttribute('hidden', next === 'globe');
  host.classList.toggle('interactive', next === 'globe');
  host.tabIndex = next === 'globe' ? 0 : -1;
  advance.hidden = next === 'projection';
  replay.hidden = next === 'discovery';

  if (next === 'globe') {
    title.innerHTML = 'Surprise!<br><em>There’s only ONE Russia!</em>';
    caption.textContent = 'The Earth is round, but our map is flat!';
    advance.textContent = 'Flatten It Again!';
  } else if (next === 'projection') {
    title.innerHTML = '<em>See?</em> We can make the map<br>start somewhere else!';
    caption.textContent = 'Both pieces of Russia fit on the same page.';
  } else {
    title.innerHTML = 'Baba, Wait…<br><em>There’s Another Russia!</em>';
    caption.textContent = 'Explaining the Mercator Projection to a Toddler';
    advance.textContent = 'Make the Earth Round! 🌎';
  }
  if (moveFocus) title.focus({ preventScroll: true });
}

function lock(value) {
  busy = value;
  for (const button of [advance, replay]) button.disabled = value;
}

function turn(from, to, meridian, duration) {
  return animate(duration, t => globe.draw(
    1, meridian, from[0] + (to[0] - from[0]) * t, from[1] + (to[1] - from[1]) * t
  ));
}

function nearestLongitude(from, target) {
  return from + ((target - from + 180) % 360 + 360) % 360 - 180;
}

advance.addEventListener('click', async () => {
  if (busy || !geography) return;
  lock(true);
  if (scene === 'discovery') {
    ink.setAttribute('hidden', '');
    await prepareGlobe();
    host.hidden = false;
    if (globe.orthographic) {
      globe.draw(1, 0, 0, 0);
      await animate(1100, t => { host.style.opacity = t; });
    } else {
      flat.setAttribute('hidden', '');
      await animate(3200, t => globe.draw(t, 0, 0, 0));
    }
    if (!reducedMotion.matches) await new Promise(resolve => setTimeout(resolve, 650));
    await turn([0, 0], REVEAL, 0, 2200);
    view = REVEAL.slice();
    showScene('globe');
  } else {
    const target = [nearestLongitude(view[0], PACIFIC), 0];
    await turn(view, target, PACIFIC, 720);
    if (globe.orthographic) {
      drawFlat(PACIFIC);
      flat.removeAttribute('hidden');
      await animate(350, t => { host.style.opacity = 1 - t; });
      host.style.opacity = '';
    } else {
      await animate(920, t => globe.draw(1 - t, PACIFIC, PACIFIC, 0));
      drawFlat(PACIFIC);
    }
    showScene('projection');
  }
  lock(false);
});

replay.addEventListener('click', () => {
  if (busy) return;
  drawFlat(0);
  showScene('discovery');
  advance.focus({ preventScroll: true });
});

function rotateBy(longitude, latitude) {
  view[0] += longitude;
  view[1] = Math.max(-85, Math.min(85, view[1] + latitude));
  globe.draw(1, 0, ...view);
}

host.addEventListener('pointerdown', event => {
  if (busy || scene !== 'globe' || !event.isPrimary || event.button !== 0) return;
  drag = { id: event.pointerId, x: event.clientX, y: event.clientY };
  host.setPointerCapture(event.pointerId);
});
host.addEventListener('pointermove', event => {
  if (busy || drag?.id !== event.pointerId) return;
  const sensitivity = 110 / Math.max(220, host.clientHeight);
  rotateBy((drag.x - event.clientX) * sensitivity, (event.clientY - drag.y) * sensitivity);
  drag.x = event.clientX;
  drag.y = event.clientY;
});
host.addEventListener('lostpointercapture', () => { drag = undefined; });
host.addEventListener('keydown', event => {
  if (busy || scene !== 'globe') return;
  const delta = { ArrowLeft: [-8, 0], ArrowRight: [8, 0], ArrowUp: [0, 8], ArrowDown: [0, -8] };
  if (!delta[event.key]) return;
  event.preventDefault();
  rotateBy(...delta[event.key]);
});
new ResizeObserver(() => {
  if (scene === 'globe' && !busy) globe.draw(1, 0, ...view);
}).observe(host);

try {
  const layers = await Promise.all(['land', 'russia'].map(async name => {
    const response = await fetch(`./geography/${name}.geojson`);
    if (!response.ok) throw new Error(`Unable to load ${name} (${response.status})`);
    return [name, await response.json()];
  }));
  geography = Object.fromEntries(layers);
  drawFlat(0);
  showScene('discovery', false);
  message.hidden = true;
  lock(false);
} catch (error) {
  console.error(error);
  message.textContent = 'The map couldn’t open. Refresh to try again.';
}
