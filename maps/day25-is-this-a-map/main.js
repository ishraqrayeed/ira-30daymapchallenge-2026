import * as THREE from './vendor/three.module.min.js';
import {configureTimeline, displayMinute, sample, screenTime, smooth} from './timeline.js';

const parameters = new URLSearchParams(location.search);
const capture = parameters.has('capture');
document.documentElement.classList.toggle('capture', capture);
const get = (id) => document.getElementById(id);
const svgNS = 'http://www.w3.org/2000/svg';
const svg = (tag, attributes, parent) => {
  const node = document.createElementNS(svgNS, tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (parent) parent.append(node);
  return node;
};
const TAU = Math.PI * 2;
const scale = 5.24;
const cameraY = -.13;
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const normalMethod = 'Magical whereabouts × Magical domains = The Weasley Clock';

async function loadJson(name) {
  const response = await fetch('./data/processed/' + name + '.json');
  if (!response.ok) throw new Error('Unable to open the magical atlas.');
  return response.json();
}

function makeClock(names, dial, lengths, angleTable) {
  const host = get('hand-view');
  // The capture compositor uses the same geometry in SVG so thousands of
  // screenshots do not depend on a persistent WebGL context.
  const captureDial = capture ? svg('svg', {viewBox: `-${scale/2} ${-scale/2-cameraY} ${scale} ${scale}`,
    class:'export-dial'},host) : null;
  const scene = new THREE.Scene();
  const camera = new THREE.OrthographicCamera(-scale/2, scale/2, scale/2, -scale/2, .1, 20);
  camera.position.set(0, cameraY, 9);
  const renderer = capture ? null : new THREE.WebGLRenderer({alpha:true, antialias:true});
  if (renderer) {
    renderer.setPixelRatio(Math.min(devicePixelRatio,2));
    host.append(renderer.domElement);
  }
  scene.add(new THREE.HemisphereLight(0xfff2d4, 0x463120, 2.4));
  const key = new THREE.DirectionalLight(0xffe1a0, 2.6);
  key.position.set(-3, 4, 7);
  scene.add(key);
  const brass = new THREE.MeshStandardMaterial({color:0xad7936, roughness:.31, metalness:.38});
  const glint = new THREE.MeshStandardMaterial({color:0xe4bb64, roughness:.33, metalness:.24});
  const shade = new THREE.MeshBasicMaterial({color:0x51331a, transparent:true, opacity:.18});
  const hands = names.map((name, index) => {
    const radius = lengths[name];
    const axis = capture ? svg('g',{},captureDial) : new THREE.Group();
    if (renderer) {
      axis.name = 'Hand_' + name;
      axis.position.z = index * .05;
      scene.add(axis);
    }
    const bar = (w,h,x,y,z,mat) => {
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(w,h,.012),mat);
      mesh.position.set(x,y,z);
      axis.add(mesh);
      return mesh;
    };
    const shaftStart = .125;
    const shaftEnd = radius + .11;
    const center = (shaftStart + shaftEnd) / 2;
    if (renderer) {
      bar(.042, shaftEnd - shaftStart, .014, center - .019, -.015, shade);
      bar(.026 + index*.0006, shaftEnd - shaftStart, 0, center, 0, brass);
      bar(.006, shaftEnd - shaftStart, -.006, center, .010, glint);
      bar(.074, .11, 0, radius-.10, .016, brass);
    } else {
      svg('line',{x1:.016,x2:.016,y1:-shaftStart,y2:-shaftEnd+.01,stroke:'#604221',
        'stroke-opacity':'.20','stroke-width':'.045','stroke-linecap':'round'},axis);
      svg('line',{x1:0,x2:0,y1:-shaftStart,y2:-shaftEnd,stroke:'#a47031',
        'stroke-width':'.030','stroke-linecap':'round'},axis);
      svg('line',{x1:-.007,x2:-.007,y1:-shaftStart,y2:-shaftEnd,stroke:'#e7ba65',
        'stroke-width':'.007','stroke-linecap':'round'},axis);
    }
    const medallion = document.createElement('span');
    medallion.className = 'medallion';
    const portrait = document.createElement('span');
    portrait.className = 'portrait';
    portrait.style.backgroundPosition = (index % 3 * 50) + '% ' + (Math.floor(index/3) * 50) + '%';
    medallion.append(portrait);
    host.append(medallion);
    const plate = document.createElement('span');
    plate.className = 'nameplate';
    plate.classList.toggle('long-name', name.length >= 6);
    plate.classList.toggle('longest-name', name.length >= 7);
    plate.textContent = name.toUpperCase();
    host.append(plate);
    return { name, axis, medallion, plate, radius };
  });
  const sector = (category) => TAU*dial.indexOf(category)/dial.length;
  const targetAngle = (name, category) => angleTable[name][category] ?? sector(category);
  const tweenAngle = (from, to, progress) => from + ((to-from+3*Math.PI)%TAU-Math.PI)*progress;
  let redraw;
  if (renderer) new ResizeObserver(() => {
    const bounds = host.getBoundingClientRect();
    renderer.setSize(bounds.width, bounds.height, false);
    if (redraw) redraw();
  }).observe(host);
  return (nameAngles, peril) => {
    host.style.setProperty('--peril', peril);
    redraw = () => renderer?.render(scene, camera);
    const poses = nameAngles.map(([category, previous, progress], i) => {
      const {name, axis, medallion, plate, radius} = hands[i];
      const from = targetAngle(name, previous);
      const to = targetAngle(name, category);
      const turn = tweenAngle(from,to,progress);
      const sectorTurn = tweenAngle(sector(previous),sector(category),progress);
      if (renderer) axis.rotation.z = -turn;
      else axis.setAttribute('transform', `rotate(${turn*180/Math.PI})`);
      const x = 50 + 100*radius*Math.sin(turn)/scale;
      const y = 50 + 100*(cameraY-radius*Math.cos(turn))/scale;
      medallion.style.left = x + '%';
      medallion.style.top = y + '%';
      const plaqueX = x - 5.85*Math.sin(sectorTurn);
      const plaqueY = y + 3.30*Math.cos(sectorTurn);
      plate.style.left = plaqueX + '%';
      plate.style.top = plaqueY + '%';
      medallion.dataset.person = name;
      medallion.dataset.angle = turn;
      medallion.dataset.radius = radius;
      plate.dataset.category = category;
      return { moving: progress < 1 && category !== previous, plate, medallion,
        boxes: [[x,y,4.20,4.38],[plaqueX,plaqueY,4.53,2.07]] };
    });
    // Keep settled portraits readable when a moving hand sweeps across one.
    for (const [index, pose] of poses.entries()) {
      let opacity = 1;
      if (pose.moving) {
        for (const [otherIndex, other] of poses.entries()) {
          if (otherIndex === index || (other.moving && otherIndex > index)) continue;
          for (const [x,y,w,h] of pose.boxes) {
            for (const [ox,oy,ow,oh] of other.boxes) {
              const gap = Math.max(Math.abs(x-ox)-(w+ow)/2, Math.abs(y-oy)-(h+oh)/2);
              opacity = Math.min(opacity, Math.max(0, Math.min(1, gap/.9)));
            }
          }
        }
      }
      pose.plate.style.opacity = pose.medallion.style.opacity = opacity;
    }
    redraw();
  };
}

function makeAtlas(atlas, places, people, hazards) {
  const map = get('atlas-map');
  const [left, top, width, height] = atlas.viewBox;
  const factor = 620/width;
  const xy = ([x,y]) => [(x-left)*factor, (-y-top)*factor];
  const mapHeight = height*factor;
  map.setAttribute('viewBox', `0 0 620 ${mapHeight}`);
  map.parentElement.style.setProperty('--atlas-ratio',620/mapHeight);
  const definitions = svg('defs',{},map);
  people.forEach((name, index) => {
    const pattern = svg('pattern',{id:'portrait-'+name, width:1, height:1,
      patternContentUnits:'objectBoundingBox'},definitions);
    svg('image',{href:'assets/textures/weasley-cameos.png', x:-(index%3), y:-Math.floor(index/3),
      width:3, height:3, preserveAspectRatio:'none'},pattern);
  });
  // Inset the clip by a pixel so the outline never traces the crop edge.
  const clip = svg('clipPath',{id:'atlas-window'},definitions);
  svg('rect',{x:.8,y:.8,width:618.4,height:mapHeight-1.6},clip);
  const paper = svg('g',{'clip-path':'url(#atlas-window)'},map);
  const countries = svg('g',{transform:`scale(${factor}) translate(${-left},${-top})`},paper);
  svg('path',{d:atlas.land,fill:'#d5c3a3',stroke:'#947c59','stroke-width':'.95',
    'vector-effect':'non-scaling-stroke','stroke-opacity':'.72','fill-rule':'evenodd'},countries);
  for (const border of atlas.countries) {
    svg('path',{d:border,fill:'none',stroke:'#9d896b','stroke-width':'.38',
      'vector-effect':'non-scaling-stroke','stroke-opacity':'.65'},countries);
  }
  const region = (x,y,text) => { svg('text',{x,y,class:'map-region'},paper).textContent = text; };
  region(62,276,'ATLANTIC');
  region(250,479,'NORTH AFRICA');

  const domainLayer = svg('g',{},map);
  const domains = Object.fromEntries(Object.entries(places).map(([id,place])=>{
    const [x,y] = xy(place.point);
    const radius = id === 'bill-home' ? 13 : id === 'reserve' ? 19 : 16;
    const group = svg('g',{'data-domain':id},domainLayer);
    const outline = svg('circle',{cx:x,cy:y,r:radius,class:'domain-outline'},group);
    const pulse = svg('circle',{cx:x,cy:y,r:radius,class:'domain-pulse',opacity:0},group);
    return [id,{radius,outline,pulse}];
  }));
  const danger = svg('path',{class:'hazard-zone',opacity:0},map);
  const destinations = svg('g',{},map);
  const display = [
    ['hogwarts', ['hogwarts'], 31, -6, 'start', 'Hogwarts'],
    ['burrow', ['burrow'], -36, 9, 'end', 'The Burrow'],
    ['ministry', ['ministry'], 47, 2, 'start', 'Ministry of Magic'],
    ['reserve', ['reserve','charlie-home'], -27, -26, 'end', 'Romanian Dragon Reserve'],
    ['egypt', ['egypt','bill-home'], -31, -18, 'end', 'Gringotts field site · Egypt'],
  ].map(([id,includes,dx,dy,anchor,name]) => {
    const group = svg('g',{},destinations);
    const leader = svg('path',{class:'map-leader'},group);
    const heading = svg('text',{'text-anchor':anchor,class:'map-label'},group);
    return {id, includes, dx, dy, heading, leader, name};
  });
  const paths = svg('g',{},map);
  const lights = svg('g',{},map);

  function drawHead(name, x, y, opacity=1, phase='located', threatened=false) {
    const point = svg('g',{'data-person':name, 'data-phase':phase, opacity},lights);
    svg('circle',{cx:x,cy:y,r:threatened?19:15.1,fill:threatened?'#a33138':'#a88b54',opacity:threatened?'.60':'.19'},point);
    svg('circle',{cx:x,cy:y,r:12.3,fill:'url(#portrait-'+name+')',stroke:threatened?'#a33138':'#8e7144','stroke-width':'1.0'},point);
    svg('title',{},point).textContent = name;
  }

  return (positions, elapsed, arrivals, states, instant, minute, peril) => {
    paths.replaceChildren();
    lights.replaceChildren();
    const points = new Map();
    const hazardIndex = hazards.findIndex(zone=>zone.start <= minute && minute < zone.end);
    const zone = hazards[hazardIndex < 0 ? hazards.length-1 : hazardIndex];
    const next = hazards[hazardIndex+1];
    const blend = hazardIndex >= 0 && next ? (minute-zone.start)/(zone.end-zone.start) : 0;
    const center = places.reserve.point;
    // Magnify the analyzed ring about its anchor for continental display only.
    danger.setAttribute('d','M'+zone.ring.map((pt,i)=>xy(pt.map((v,j)=>
      center[j]+180*(v+(next && blend ? (next.ring[i][j]-v)*blend : 0)-center[j]))).join(',')).join(' L')+'Z');
    danger.setAttribute('opacity',peril);
    const occupied = new Set(positions.flatMap(([,state])=>state.point ? [JSON.stringify(state.point)] : []));
    for (const [name, state] of positions) {
      if (state.point) {
        const key = JSON.stringify(state.point);
        if (!points.has(key)) points.set(key,{pos:state.point, names:[]});
        points.get(key).names.push(name);
        if (state.mode === 'Broomstick' || state.mode === 'Walking') {
          if (state.category === 'Travelling' && state.mode === 'Broomstick') {
            const [targetX,targetY] = xy(places[state.target].point);
            svg('circle',{cx:targetX,cy:targetY,r:13,fill:'none',stroke:'#bd9c68',
              'stroke-width':'.7','stroke-opacity':'.65'},paths);
          }
          const recent = states[name].filter(row => row[0] >= state.start - 6 && row[0] <= state.start && row[4] === state.mode && row[3]);
          if (recent.length > 1) {
            const d = recent.map(row => xy(row[3]).join(',')).join(' L');
            svg('path',{d:'M'+d,stroke:'#a98147','stroke-opacity':'.51','stroke-width':'.8',fill:'none'},paths);
          }
        }
      } else if (state.origin) {
        const phase = instant ? .12 : Math.max(0, Math.min(1, (elapsed - screenTime(state.start)) / (screenTime(state.start+1)-screenTime(state.start))));
        const arriving = phase > .54;
        const anchor = places[arriving ? state.target : state.origin].point;
        const [x, y] = xy(anchor);
        const lift = occupied.has(JSON.stringify(anchor)) ? 28 : 0;
        const opacity = arriving ? Math.min(1,(phase-.54)/.38) : Math.max(0,1-phase/.45);
        if (lift) svg('path',{d:`M${x},${y} v-${lift}`,stroke:'#92754b',
          'stroke-width':'.8',opacity},lights);
        drawHead(name,x,y-lift,opacity,arriving ? 'arriving' : 'departing');
        const color = state.mode === 'Floo Network' ? '#548366' : '#a67e3a';
        if (!instant && phase < .5) {
          for (let i=0;i<5;i++) {
            const turn = i*TAU/5;
            const scatter = 5+23*phase;
            svg('circle',{cx:x+Math.cos(turn)*scatter,cy:y-lift+Math.sin(turn)*scatter,
              r:1.2,fill:color,opacity:Math.sin(phase*TAU)*.66},lights);
          }
        }
        svg('circle',{cx:x,cy:y,r:13+phase*8,fill:'none',stroke:color,
          'stroke-width':'.8',opacity:(1-phase)*.72},lights);
      }
    }
    for (const {pos,names} of points.values()) {
      const [x,y] = xy(pos);
      if (names.length === 1) {
        const state = positions.find(([name])=>name===names[0])[1];
        drawHead(names[0],x,y,1,state.mode ? 'moving' : 'located',state.category==='Mortal Peril');
      } else {
        const baseline = y + 33;
        svg('path',{d:`M${x},${y} V${baseline}`,stroke:'#92754b','stroke-width':'.8'},lights);
        names.forEach((name,index)=>drawHead(name,x+(index-(names.length-1)/2)*26,baseline));
      }
    }

    for (const {id,includes,dx,dy,heading,leader,name:defaultName} of display) {
      const home = positions.find(([,state])=>state.place!==id && includes.includes(state.place));
      const anchor = places[home ? home[1].place : id];
      const [x,y] = xy(anchor.point);
      heading.textContent = home ? anchor.name+' · '+anchor.region : defaultName;
      heading.setAttribute('x',x+dx);
      heading.setAttribute('y',y+dy);
      leader.setAttribute('d',`M${x},${y} l${dx*.83},${dy*.81}`);
    }

    for (const [id,{outline,pulse,radius}] of Object.entries(domains)) {
      const entered = arrivals.findLast(event=>event.place===id && screenTime(event.minute)<=elapsed);
      const age = entered ? elapsed-screenTime(entered.minute) : Infinity;
      const power = instant ? 0 : Math.max(0,1-age/1.9);
      const color = entered?.mode === 'Floo Network' ? '#4e7f63' : '#a67e3a';
      outline.style.stroke = power > 0 ? color : '';
      outline.style.strokeOpacity = .51 + power*.45;
      outline.style.fillOpacity = .07 + power*.20;
      pulse.setAttribute('r',radius+19*(1-power));
      pulse.setAttribute('stroke',color);
      pulse.setAttribute('opacity',power*.85);
    }

  };
}

async function initialize() {
  const [meta, states, events, atlas] = await Promise.all(
    ['simulation_metadata','clock_states','clock_events','atlas'].map(loadJson));
  configureTimeline(meta.timeline);
  const body = document.querySelector('.body-render');
  await Promise.all([document.fonts.ready, body.decode()]);
  const clock = makeClock(meta.people,meta.dial,meta.hand_lengths,meta.hand_angles);
  const map = makeAtlas(atlas,meta.places,meta.people,meta.hazards);
  const arrivals = Object.entries(states).flatMap(([person,frames])=>frames.flatMap((row,index)=>{
    if (!index || !row[2] || row[2]===frames[index-1][2]) return [];
    return [{person,minute:row[0],place:row[2],mode:row[4] || frames[index-1][4]}];
  })).sort((a,b)=>a.minute-b.minute);
  const groupedEvents = Object.fromEntries(meta.people.map(name => [name, events.filter(event => event.person===name)]));
  const play = get('play');
  get('open-notes').addEventListener('click',()=>get('atlas-notes').showModal());
  const scrub = get('scrub');
  const time = get('clock-time');
  const incident = get('incident');
  const query = new URLSearchParams(location.search);
  const tourStart = query.has('arthur') ? 1031 : query.has('charlie') ? 412 : query.has('dragon') ? 808 : null;
  let seconds = screenTime(tourStart ?? meta.poster_minute);
  let playing = false;
  let lastUpdate = 0;
  let rate = 1;
  function render(elapsed, staticMinute = null) {
    const minute = staticMinute ?? Math.round(displayMinute(elapsed)*1e8)/1e8;
    const snap = staticMinute !== null || (reducedMotion.matches && !capture);
    const opening = meta.hazards[0].start;
    const ending = meta.hazards.at(-1).end;
    const active = minute>=opening && minute<ending;
    const contained = minute>=ending && minute<ending+28;
    const peril = snap ? Number(active) : active
      ? .78+.22*smooth((elapsed-screenTime(opening))/.7)
      : Math.max(0,1-(elapsed-screenTime(ending))/1.05)*Number(contained);
    const readings = meta.people.map(name => [name,sample(states[name],minute)]);
    const angles = readings.map(([name,state]) => {
      const opportunity = groupedEvents[name];
      const index = opportunity.findLastIndex(event => event.minute <= minute + 1e-7);
      const prior = opportunity[index-1]?.category ?? state.category;
      const transition = screenTime(opportunity[index].minute);
      return [state.category,prior,snap || index===0 ? 1 : smooth((elapsed-transition-(state.category==='Travelling'?0:.13))/.42)];
    });
    clock(angles,peril);
    map(readings,elapsed,arrivals,states,snap,minute,peril);
    const hour = String(Math.floor((minute+1e-7)/60)).padStart(2,'0');
    const min = String(Math.floor(minute+1e-7)%60).padStart(2,'0');
    time.textContent = hour + ':' + min;
    time.dateTime = meta.date + 'T' + time.textContent + ':00Z';
    scrub.value = Math.floor(minute);
    const message = active ? 'A dragon has escaped its enclosure.'
      : contained ? 'The dragon has been contained.' : '';
    if (incident.textContent !== message) incident.textContent = message;
    incident.classList.toggle('danger',active);
  }
  function setPlaying(value) {
    playing = value;
    play.textContent = playing ? 'Pause' : 'Play';
    lastUpdate = 0;
    if (playing) requestAnimationFrame(tick);
  }
  function tick(now) {
    if (!playing) return;
    if (lastUpdate) seconds = Math.min(meta.duration_seconds,seconds+(now-lastUpdate)*rate/1000);
    lastUpdate = now;
    render(seconds);
    if (seconds < meta.duration_seconds) requestAnimationFrame(tick);
    else setPlaying(false);
  }
  play.addEventListener('click',()=>{
    if (!playing && seconds >= meta.duration_seconds) seconds = 0;
    setPlaying(!playing);
  });
  get('restart').addEventListener('click',()=>{
    seconds = 0;
    if (!playing) setPlaying(true);
  });
  scrub.addEventListener('input',()=>{
    setPlaying(false);
    seconds = screenTime(Number(scrub.value));
    render(seconds,Number(scrub.value));
  });
  get('speed').addEventListener('change',event => { rate=Number(event.target.value); });
  window.weasley = {render, meta};
  render(seconds,tourStart ?? meta.poster_minute);
  document.documentElement.dataset.ready='true';
  if (tourStart !== null && !reducedMotion.matches) setPlaying(true);
}

initialize().catch(error=>{
  get('error').hidden=false;
  get('error').textContent=error.message;
  console.error(error);
});
