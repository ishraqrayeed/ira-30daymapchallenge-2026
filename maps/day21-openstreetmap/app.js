import { fleetAt, PLAYBACK_RATE, positionAt, timeLabel } from "./replay.mjs";

const $ = (id) => document.getElementById(id);
const mapNode = $("map");
const canvas = $("fleet");
const ctx = canvas.getContext("2d");
const button = $("play");
const slider = $("timeline");
const caption = $("caption");
const palette = { ER: "#FFE45E", AS: "#FF79AC" };
const ink = "#462449";
// OSM berth 166878947 is the shared sailing endpoint at Pier 11.
const pier11Berth = [-74.0055028, 40.7024496];
const compact = matchMedia("(max-width: 600px)");
const dock = document.querySelector(".dock");
const ticket = document.querySelector(".ticket");

const collection = (features) => ({ type: "FeatureCollection", features });
const feature = (type, coordinates, properties) => ({
  type: "Feature", geometry: { type, coordinates }, properties,
});

async function loadAsset(filename) {
  const response = await fetch(`assets/${filename}`);
  if (!response.ok) throw new Error(`${filename}: HTTP ${response.status}`);
  return response.json();
}

function addLabels(map, piers) {
  const boroughs = [
    ["Manhattan", [-73.988, 40.754]],
    ["Brooklyn", [-73.956, 40.7095]],
    ["Queens", [-73.936, 40.753]],
  ];
  for (const [name, coordinates] of boroughs) {
    const element = document.createElement("span");
    element.className = "borough";
    element.textContent = name;
    new maplibregl.Marker({ element }).setLngLat(coordinates).addTo(map);
  }

  for (const pier of piers.filter((p) => p.label)) {
    const element = document.createElement("span");
    element.className = "pier";
    const name = document.createElement("span");
    name.className = "pier-title";
    if ([17, 87, 113].includes(pier.id)) name.classList.add("west");
    if (pier.id === 19) name.classList.add("secondary");
    name.textContent = pier.label;
    element.append(name);
    new maplibregl.Marker({ element }).setLngLat(pier.coordinates).addTo(map);
  }
}

function addGeography(map, land, streets, routes, replay) {
  map.addSource("land", { type: "geojson", data: land });
  map.addSource("streets", { type: "geojson", data: streets });
  map.addSource("routes", { type: "geojson", data: routes });
  const displayPiers = replay.piers.map((pier) =>
    pier.id === 87 ? { ...pier, coordinates: pier11Berth } : pier);
  map.addSource("piers", { type: "geojson", data: collection(displayPiers.map((pier) =>
    feature("Point", pier.coordinates, {}))) });
  map.addLayer({ id: "land", type: "fill", source: "land", paint: { "fill-color": "#F6B38B" } });
  map.addLayer({ id: "streets", type: "line", source: "streets", paint: {
    "line-color": "#CF8B72",
    "line-opacity": 0.54,
    "line-width": ["interpolate", ["linear"], ["zoom"], 11, 0.42, 14, 0.8, 16, 1.45],
  } });
  const routeOffset = ["match", ["get", "route"], "ER", 2.5, -2.5];
  const routeLayout = { "line-join": "round", "line-cap": "round" };
  map.addLayer({ id: "route-outline", type: "line", source: "routes", layout: routeLayout,
    paint: { "line-color": "#103E49", "line-opacity": 0.72, "line-width": 4.5,
      "line-offset": routeOffset } });
  map.addLayer({ id: "routes", type: "line", source: "routes", layout: routeLayout,
    paint: { "line-color": ["match", ["get", "route"], "ER", palette.ER, palette.AS],
      "line-opacity": 0.9, "line-width": 3, "line-offset": routeOffset } });
  map.addLayer({ id: "piers", type: "circle", source: "piers", paint: {
    "circle-radius": 3, "circle-color": ink, "circle-stroke-color": "#FFF1D5",
    "circle-stroke-width": 1.2,
  } });
  addLabels(map, displayPiers);
}

function drawWake(boat, project) {
  const length = Math.min(boat.metres, 340);
  if (length < 1) return;
  // Include every turn on the traveled portion, even between fade samples.
  const end = boat.metres - length;
  const distances = new Set(Array.from({ length: 19 }, (_, i) => boat.metres - length * i / 18));
  for (const vertex of boat.path) {
    if (vertex[2] > end && vertex[2] < boat.metres) distances.add(vertex[2]);
  }
  ctx.save();
  ctx.lineCap = "round";
  ctx.strokeStyle = palette[boat.route];
  let head = project(boat.position);
  for (const distance of [...distances].sort((a, b) => b - a).slice(1)) {
    const tail = project(positionAt(boat.path, distance));
    const fade = (distance - end) / length;
    ctx.globalAlpha = 0.98 * fade ** 0.85;
    ctx.lineWidth = 1 + 5 * fade;
    ctx.beginPath();
    ctx.moveTo(head.x, head.y);
    ctx.lineTo(tail.x, tail.y);
    ctx.stroke();
    head = tail;
  }
  ctx.restore();
}

function drawBoat(boat, project) {
  const center = project(boat.position);
  const before = project(positionAt(boat.path, boat.metres - 12));
  const after = project(positionAt(boat.path, boat.metres + 12));
  ctx.save();
  ctx.translate(center.x, center.y);
  ctx.rotate(Math.atan2(after.y - before.y, after.x - before.x) + Math.PI / 2);
  if (compact.matches) ctx.scale(0.88, 0.88);
  ctx.lineJoin = "round";
  ctx.lineWidth = 1.6;
  ctx.strokeStyle = ink;
  ctx.fillStyle = palette[boat.route];
  ctx.beginPath();
  ctx.moveTo(0, -11);
  ctx.quadraticCurveTo(5.9, -8, 6.2, -3.1);
  ctx.lineTo(6, 7.2);
  ctx.quadraticCurveTo(0, 10, -6, 7.2);
  ctx.lineTo(-6.2, -3.1);
  ctx.quadraticCurveTo(-5.9, -8, 0, -11);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = ink;
  ctx.beginPath();
  ctx.roundRect(-3.2, -3.2, 6.4, 7.5, 1.3);
  ctx.fill();
  ctx.fillStyle = "#FFF1D5";
  ctx.fillRect(-2.1, -2, 4.2, 1.6);
  ctx.restore();
}

async function start() {
  const [replay, land, streets, routes] = await Promise.all(
    ["replay.json", "land.geojson", "streets.geojson", "routes.geojson"].map(loadAsset),
  );
  const map = new maplibregl.Map({
    container: mapNode,
    style: { version: 8, sources: {}, layers: [
      { id: "water", type: "background", paint: { "background-color": "#075661" } },
    ] },
    center: [-73.968, 40.74],
    zoom: 12,
    maxZoom: 15.5,
    minZoom: 10,
    maxBounds: [[-74.085, 40.635], [-73.85, 40.85]],
    attributionControl: false,
    dragRotate: false,
    pitchWithRotate: false,
    touchPitch: false,
    renderWorldCopies: false,
  });
  map.touchZoomRotate.disableRotation();

  let time = replay.initial;
  let playing = false;
  let previousFrame = null;
  let animation = null;
  let lastSecond = -1;
  const displayDate = new Intl.DateTimeFormat("en-US", {
    weekday: "long", month: "short", day: "numeric", year: "numeric", timeZone: "UTC",
  }).format(new Date(`${replay.date}T12:00:00Z`));
  $("service-date").textContent = displayDate;
  slider.min = replay.start;
  slider.max = replay.end;
  $("start").textContent = timeLabel(replay.start);
  $("end").textContent = timeLabel(replay.end);

  function render() {
    const ratio = devicePixelRatio || 1;
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (canvas.width !== Math.round(width * ratio) || canvas.height !== Math.round(height * ratio)) {
      canvas.width = Math.round(width * ratio);
      canvas.height = Math.round(height * ratio);
    }
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, width, height);
    const fleet = fleetAt(replay, time);
    const project = ([lng, lat]) => map.project([lng, lat]);
    if (playing) for (const boat of fleet) if (boat.moving) drawWake(boat, project);
    for (const boat of fleet) drawBoat(boat, project);
    canvas.dataset.boats = String(fleet.length);
    if (Math.floor(time) === lastSecond) return;
    lastSecond = Math.floor(time);
    const label = timeLabel(time);
    $("clock").textContent = label;
    $("count").value = fleet.length;
    slider.value = lastSecond;
    slider.setAttribute("aria-valuetext", `${label}, NYC time`);
  }

  function setPlaying(value) {
    playing = value;
    previousFrame = null;
    button.setAttribute("aria-pressed", String(value));
    button.setAttribute("aria-label", value ? "Pause replay" : "Play replay");
    $("play-text").textContent = value ? "Pause" : "Play";
    cancelAnimationFrame(animation);
    if (value) animation = requestAnimationFrame(tick);
    render();
  }

  function tick(timestamp) {
    if (previousFrame !== null) {
      time = Math.min(time + Math.min(timestamp - previousFrame, 100) * PLAYBACK_RATE / 1000, replay.end);
    }
    previousFrame = timestamp;
    if (time === replay.end) {
      setPlaying(false);
      return;
    }
    render();
    animation = requestAnimationFrame(tick);
  }

  slider.addEventListener("input", () => {
    time = Number(slider.value);
    setPlaying(false);
  });
  button.addEventListener("click", () => {
    if (!playing && time >= replay.end) time = replay.start;
    setPlaying(!playing);
  });

  function fit() {
    const width = mapNode.clientWidth;
    const height = mapNode.clientHeight;
    const sidePanels = width >= 850;
    const bearing = sidePanels ? -33 : 23;
    const radians = bearing * Math.PI / 180;
    const cos = Math.cos(radians);
    const sin = Math.sin(radians);
    const padding = sidePanels
      ? { left: ticket.offsetLeft + Math.max(ticket.offsetWidth, dock.offsetWidth) + 38,
          right: 80, top: 82, bottom: 68 }
      : { left: 62, right: 56, top: ticket.offsetTop + ticket.offsetHeight + 30,
          bottom: height - dock.offsetTop + 30 };

    // Fit actual ferry vertices in the rotated view. An axis-aligned geographic
    // envelope would reserve space for empty corners beyond the corridor.
    const points = replay.patterns.flatMap(({ legs }) => legs.flat())
      .concat(replay.piers.map(({ coordinates }) => coordinates))
      .map(([lng, lat]) => maplibregl.MercatorCoordinate.fromLngLat([lng, lat]))
      .map(({ x, y }) => [cos * x + sin * y, -sin * x + cos * y]);
    const xs = points.map(([x]) => x);
    const ys = points.map(([, y]) => y);
    const west = Math.min(...xs);
    const east = Math.max(...xs);
    const north = Math.min(...ys);
    const south = Math.max(...ys);
    const scale = Math.min(
      Math.max(width - padding.left - padding.right, 1) / (east - west),
      Math.max(height - padding.top - padding.bottom, 1) / (south - north),
    );
    const zoom = Math.min(14.2, Math.log2(scale / 512));
    const pixels = 512 * 2 ** zoom;
    const x = (west + east) / 2 - (padding.left - padding.right) / (2 * pixels);
    const y = (north + south) / 2 - (padding.top - padding.bottom) / (2 * pixels);
    const center = new maplibregl.MercatorCoordinate(cos * x - sin * y, sin * x + cos * y).toLngLat();
    map.jumpTo({ center, zoom, bearing });
  }

  map.on("load", async () => {
    addGeography(map, land, streets, routes, replay);
    await document.fonts.ready;
    fit();
    map.once("idle", () => {
      map.on("move", render);
      map.on("resize", () => {
        fit();
        render();
      });
      button.disabled = false;
      slider.disabled = false;
      setPlaying(false);
    });
  });
  map.on("error", ({ error }) => {
    console.error(error);
    caption.textContent = "A map layer could not load. Reload to try again.";
  });
}

start().catch((error) => {
  console.error(error);
  caption.textContent = "The replay could not load. Serve this folder over local HTTP and reload.";
});
