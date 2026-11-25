const local = (path) => new URL(path, location.href).href;
const font = ['Noto Sans Regular'];
const water = '#78aeb5';
const land = '#e8dfc9';
const stone = '#c3a080';
const stoneEdge = '#70533e';
const zoom = (low, high) => ['interpolate', ['linear'], ['zoom'], 11, low, 17, high];
const fill = (id, source, color, outline, filter) => ({
  id, source, type: 'fill',
  ...(filter && { filter }),
  paint: { 'fill-color': color, ...(outline && { 'fill-outline-color': outline }) },
});
const line = (id, source, color, width, dash, filter) => ({
  id, source, type: 'line', ...(filter && { filter }),
  layout: { 'line-join': 'round', 'line-cap': 'round' },
  paint: { 'line-color': color, 'line-width': width, ...(dash && { 'line-dasharray': dash }) },
});
const named = ['!=', ['get', 'name'], ''];
const namedPlace = (name) => ['==', ['get', 'name'], name];
const label = (id, source, filter, size, color, options = {}) => ({
  id, source, type: 'symbol', filter,
  ...(options.minzoom && { minzoom: options.minzoom }),
  layout: {
    'text-field': ['get', 'name'], 'text-font': font, 'text-size': size,
    'text-padding': 3, 'text-max-width': options.maxWidth || 13,
    ...(options.layout || {}),
  },
  paint: { 'text-color': color, 'text-halo-color': options.halo || '#efe5cf', 'text-halo-width': options.haloWidth ?? .67 },
});

const majorNames = ['Hogwarts Castle', 'Forbidden Forest', 'Black Lake', 'Quidditch Pitch'];
const details = ['Great Hall', 'Central Hall', 'Astronomy Tower', 'Clock Tower', 'Greenhouses',
  'Viaduct Courtyard', 'Boathouse', 'Flying Class Lawn'];
const oneOf = (names) => ['in', ['get', 'name'], ['literal', names]];

const layers = [
  { id: 'land', type: 'background', paint: { 'background-color': land } },
  fill('grass', 'grassland', '#b9cc91', '#a1b587'),
  { id: 'grass-texture', source: 'grassland', type: 'fill',
    paint: { 'fill-pattern': 'grass-dots', 'fill-opacity': .58 } },
  fill('wood', 'woodland', '#426b50', '#31563f'),
  { id: 'wood-pattern', source: 'woodland', type: 'fill',
    paint: { 'fill-pattern': 'wood-trees', 'fill-opacity': .74 } },
  fill('gardens', 'gardens', '#a1b77d', '#7d9a6d'),
  fill('sports', 'sports', '#96b887', '#54795b', named),
  fill('playing-field', 'sports', '#afc895', '#e3e8bf', ['!', named]),
  fill('water', 'water', water, '#487d86'),
  line('stream-casing', 'waterways', '#719da1', zoom(1.5, 5.6)),
  line('streams', 'waterways', water, zoom(1, 4)),
  fill('courtyards', 'courtyards', '#d9cbb0', '#a7977b'),
  line('road-casing', 'roads', '#b8a995', zoom(2.8, 10)),
  line('road-fill', 'roads', '#fff8e9', zoom(1.6, 8.5)),
  line('footpath-halo', 'footpaths', '#f4ecd9', zoom(1.1, 4)),
  line('footpath', 'footpaths', '#92765a', zoom(1.04, 2.9), [1.7, 2]),
  line('bridge-casing', 'bridges', stoneEdge, zoom(2.7, 10)),
  line('bridge-fill', 'bridges', '#e9d9bb', zoom(1.5, 7)),
  line('wall-casing', 'walls', '#846b53', zoom(1.6, 5)),
  line('wall-fill', 'walls', '#cfb592', zoom(.7, 2.8)),
  { id: 'building-shadow', type: 'fill', source: 'buildings',
    paint: { 'fill-color': '#61594b', 'fill-opacity': .24, 'fill-translate': [1.65, 2.4] } },
  fill('building-fill', 'buildings', [
    'case', ['any', ['>=', ['index-of', 'Tower', ['get', 'name']], 0], namedPlace('Owlery')],
    '#b78f72', stone,
  ], stoneEdge),
  fill('greenhouse-fill', 'greenhouses', '#91ad91', '#4e715a'),
  line('architectural-details', 'building_lines', stoneEdge, zoom(.55, 1.4)),
  label('detail-labels', 'places', oneOf(details), zoom(9, 14), '#594735', {
    minzoom: 11.6, halo: '#efe5cf',
    layout: { 'text-variable-anchor': ['left', 'right', 'top', 'bottom', 'center'], 'text-radial-offset': .27 },
  }),
  label('other-landmarks', 'places', ['!', oneOf([...majorNames, ...details])], zoom(9, 13), '#594735', {
    minzoom: 13.5, halo: '#efe5cf',
  }),
  label('small-poi', 'poi', named, zoom(9, 13), '#594735', {
    halo: '#efe5cf', layout: { 'text-variable-anchor': ['top', 'bottom', 'left', 'right'], 'text-radial-offset': .45 },
  }),
  label('pitch-label', 'places', namedPlace('Quidditch Pitch'), zoom(10, 15), '#314d33', {
    halo: '#d5e2bb', layout: { 'icon-image': 'pitch', 'text-anchor': 'top', 'text-offset': [0, .75] },
  }),
  label('wood-label', 'places', namedPlace('Forbidden Forest'), zoom(12, 19), '#244333', {
    halo: '#e8dfc9', layout: { 'text-letter-spacing': .15, 'text-transform': 'uppercase' },
  }),
  label('lake-label', 'places', namedPlace('Black Lake'), zoom(14, 22), '#234e57', {
    haloWidth: 0, layout: { 'text-rotate': -73 },
  }),
  label('castle-label', 'places', namedPlace('Hogwarts Castle'), zoom(16, 25), '#283d32', {
    halo: '#efe5cf', haloWidth: .88,
    layout: { 'icon-image': 'castle', 'text-anchor': 'bottom', 'text-offset': [0, -.64] },
  }),
];

function draw(map, id, size, render) {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size * 2;
  const ctx = canvas.getContext('2d');
  ctx.scale(2, 2);
  render(ctx);
  map.addImage(id, ctx.getImageData(0, 0, canvas.width, canvas.height), { pixelRatio: 2 });
}

function addSymbols(map) {
  draw(map, 'wood-trees', 128, (ctx) => {
    let seed = 2505;
    const random = () => {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      return seed / 2 ** 32;
    };
    for (let row = 4; row < 128; row += 9) {
      for (let column = 4; column < 128; column += 9) {
        const x = column + (random() - .5) * 6;
        const y = row + (random() - .5) * 6;
        const size = .7 + random();
        ctx.strokeStyle = '#1e402e';
        ctx.globalAlpha = .25 + random() * .64;
        ctx.lineWidth = .68;
        ctx.beginPath();
        ctx.moveTo(x - size, y + size * .48);
        ctx.lineTo(x, y - size);
        ctx.lineTo(x + size, y + size * .48);
        ctx.moveTo(x, y - size * .2);
        ctx.lineTo(x, y + size);
        ctx.stroke();
      }
    }
  });
  draw(map, 'grass-dots', 32, (ctx) => {
    ctx.fillStyle = '#759367';
    for (const [x, y] of [[5, 4], [23, 7], [4, 14], [14, 16], [28, 22], [10, 26], [21, 29]]) {
      ctx.fillRect(x, y, .8, .8);
    }
  });
  draw(map, 'castle', 14, (ctx) => {
    ctx.fillStyle = '#65524a';
    ctx.fillRect(2, 4, 10, 8);
    for (const x of [2, 6, 10]) ctx.fillRect(x, 2, 2, 3);
    ctx.clearRect(6, 8, 2, 4);
  });
  draw(map, 'pitch', 12, (ctx) => {
    ctx.strokeStyle = '#307061';
    ctx.strokeRect(1.5, 2.5, 9, 7);
    ctx.beginPath();
    ctx.moveTo(6, 2.5);
    ctx.lineTo(6, 9.5);
    ctx.stroke();
  });

}

async function init() {
  const response = await fetch(local('data/processed/manifest.json'));
  if (!response.ok) throw new Error('Map data could not be loaded.');
  const { bounds, layers: counts } = await response.json();
  const [[west, south], [east, north]] = bounds;
  const buffer = (east - west) * .18;
  const maxBounds = [[west - buffer, south - buffer], [east + buffer, north + buffer]];
  const sources = Object.fromEntries(Object.keys(counts).map((source) => [
    source, { type: 'geojson', data: local('data/processed/' + source + '.geojson') },
  ]));
  const map = new maplibregl.Map({
    container: 'map', bounds, fitBoundsOptions: { padding: 0 }, maxBounds,
    maxZoom: 17, pitchWithRotate: false, dragRotate: false, touchPitch: false,
    attributionControl: false, renderWorldCopies: false,
    style: { version: 8, glyphs: local('vendor/glyphs/') + '{fontstack}/{range}.pbf', sources,
      layers: [layers[0]] },
  });
  map.on('error', ({ error }) => {
    window.openWizardError = error.message;
    const status = document.querySelector('#status');
    status.hidden = false;
    status.textContent = 'The map could not finish loading. Reload to try again.';
    console.error(error);
  });
  map.touchZoomRotate?.disableRotation();
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
  map.on('load', () => {
    map.setMinZoom(map.getZoom());
    addSymbols(map);
    for (const layer of layers.slice(1)) map.addLayer(layer);
    const clickable = ['building-fill', 'greenhouse-fill', 'courtyards', 'castle-label',
      'small-poi', 'pitch-label'];
    map.on('click', (event) => {
      const feature = map.queryRenderedFeatures(event.point, { layers: clickable })
        .find(({ properties }) => properties.name);
      if (feature) new maplibregl.Popup().setLngLat(event.lngLat).setText(feature.properties.name).addTo(map);
    });
    map.once('idle', async () => {
      await document.fonts.ready;
      document.documentElement.dataset.mapReady = 'true';
    });
  });
}

init().catch((error) => {
  const status = document.querySelector('#status');
  status.hidden = false;
  status.textContent = error.message;
  console.error(error);
});
