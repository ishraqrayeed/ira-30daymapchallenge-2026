import * as THREE from 'three';
import { OrbitControls } from './vendor/OrbitControls.js';

const STEP_COUNT = 1;
const PITCH_Y = 0.08;
const MARKINGS = '#819e9c';
const ARROW_START = new THREE.Vector3(-48, .1, -25);
const ARROW_END = new THREE.Vector3(-24, .1, -25);
const color = (hex) => new THREE.Color(hex);

function makePitch() {
  const group = new THREE.Group();
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(105, 68), new THREE.ShaderMaterial({
    transparent: true,
    uniforms: {
      fade: { value: 1 },
      ground: { value: color('#123b3b') },
      edge: { value: color('#102c32') },
    },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
      }`,
    fragmentShader: `
      uniform vec3 ground;
      uniform float fade;
      uniform vec3 edge;
      varying vec2 vUv;
      void main() {
        float light = exp(-2.4 * dot(vUv - vec2(.67,.51), vUv - vec2(.67,.51)));
        float stripes = mod(floor(vUv.x * 14.), 2.);
        float grain = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898,78.233))) * 43758.5453);
        gl_FragColor = vec4(mix(edge, ground, light) * (.73 + stripes*.073 + grain*.028), fade);
        #include <colorspace_fragment>
      }`,
  }));
  floor.rotation.x = -Math.PI / 2;
  group.add(floor);
  const slab = new THREE.Mesh(new THREE.BoxGeometry(105, 1.55, 68),
    new THREE.MeshBasicMaterial({ color: '#0b242c', transparent: true }));
  slab.position.y = -.80;
  group.add(slab);

  const markings = [];
  function line(points, y = PITCH_Y) {
    for (let i = 1; i < points.length; i++) {
      const [ax, az] = points[i - 1];
      const [bx, bz] = points[i];
      const distance = Math.hypot(bx - ax, bz - az);
      const dx = (bz - az) * .098 / distance;
      const dz = (ax - bx) * .098 / distance;
      const a = [ax + dx, y, az + dz], b = [ax - dx, y, az - dz];
      const c = [bx + dx, y, bz + dz], d = [bx - dx, y, bz - dz];
      markings.push(...a, ...b, ...c, ...c, ...b, ...d);
    }
  }
  function arc(x, z, r, a, b, y = PITCH_Y) {
    line(Array.from({ length: 65 }, (_, i) => {
      const theta = THREE.MathUtils.lerp(a, b, i / 64);
      return [x + r * Math.cos(theta), z + r * Math.sin(theta)];
    }), y);
  }
  line([[-52.5,-34], [52.5,-34], [52.5,34], [-52.5,34], [-52.5,-34]]);
  line([[0,-34], [0,34]]);
  arc(0, 0, 9.15, 0, 2 * Math.PI);
  arc(0, 0, .19, 0, 2 * Math.PI);
  for (const side of [-1, 1]) {
    const end = side * 52.5;
    for (const [depth, halfWidth] of [[16.5, 20.16], [5.5, 9.16]]) {
      line([[end, -halfWidth], [end - side * depth, -halfWidth],
        [end - side * depth, halfWidth], [end, halfWidth]]);
    }
    const spot = end - side * 11;
    const angle = Math.acos(5.5 / 9.15);
    const facing = side === 1 ? Math.PI : 0;
    arc(spot, 0, 9.15, facing - angle, facing + angle);
    arc(spot, 0, .19, 0, 2 * Math.PI);
    for (const z of [-34, 34]) {
      const from = Math.atan2(-Math.sign(z), 0);
      arc(end, z, 1, from, from - side * Math.sign(z) * Math.PI / 2);
    }
  }
  const segments = new THREE.BufferGeometry();
  segments.setAttribute('position', new THREE.Float32BufferAttribute(markings, 3));
  group.add(new THREE.Mesh(segments, new THREE.MeshBasicMaterial({
    color: MARKINGS, transparent: true, opacity: .98, side: THREE.DoubleSide,
  })));

  for (const side of [-1, 1]) {
    const goals = [];
    function goalLine(a, b) { goals.push(...a, ...b); }
    const front = side * 52.5;
    const back = front + side * 1.8;
    const width = 3.66;
    const bar = 2.44;
    for (const z of [-width, width]) {
      goalLine([front, 0, z], [front, bar, z]);
      goalLine([front, bar, z], [back, bar, z]);
      goalLine([back, bar, z], [back, 0, z]);
      goalLine([back, 0, z], [front, 0, z]);
    }
    goalLine([front, bar, -width], [front, bar, width]);
    goalLine([back, bar, -width], [back, bar, width]);
    goalLine([back, 0, -width], [back, 0, width]);
    const goalGeometry = new THREE.BufferGeometry();
    goalGeometry.setAttribute('position', new THREE.Float32BufferAttribute(goals, 3));
    const goal = new THREE.LineSegments(goalGeometry, new THREE.LineBasicMaterial({
      color: MARKINGS, transparent: true, opacity: .84,
    }));
    group.add(goal);
    if (side === 1) group.userData.attackGoal = goal;
  }
  group.traverse((object) => {
    if (object.material) object.userData.opacity = object.material.opacity;
  });
  group.userData.fade = floor.material.uniforms.fade;
  return group;
}

const TRACK_COLORS = ['#d9785d', '#e5b84f', '#ffe5a0', '#fff4d6', '#a5dfff', '#ffffff'];
const TRACK_Y = .125;

function panelGeometry(events) {
  const geometry = new THREE.InstancedBufferGeometry();
  const ribbon = [], indices = [];
  for (let i = 0; i <= STEP_COUNT; i++) {
    const t = i / STEP_COUNT;
    ribbon.push(t, -1, 0, t, 1, 0);
    if (i < STEP_COUNT) {
      const j = 2 * i;
      indices.push(j, j + 2, j + 1, j + 1, j + 2, j + 3);
    }
  }
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(ribbon, 3));
  geometry.setIndex(indices);
  geometry.setAttribute('ends', new THREE.InstancedBufferAttribute(
    new Float32Array(events.flatMap((row) => [...row.start, ...row.end])), 4));
  geometry.setAttribute('timing', new THREE.InstancedBufferAttribute(
    new Float32Array(events.flatMap((row, i) =>
      [row.birth, row.duration, Number(row.shootout), i])), 4));
  geometry.setAttribute('category', new THREE.InstancedBufferAttribute(
    new Float32Array(events.map((row) => row.category)), 1));
  geometry.instanceCount = events.length;
  return geometry;
}

function buildWeb(events) {
  const palette = TRACK_COLORS.map(color);
  const material = new THREE.ShaderMaterial({
    transparent: true, side: THREE.DoubleSide, depthWrite: false, forceSinglePass: true,
    uniforms: {
      elapsed: { value: 0 }, dim: { value: 1 }, selected: { value: -1 },
      viewport: { value: new THREE.Vector2(1, 1) }, weight: { value: 1 },
      palette: { value: palette },
    },
    vertexShader: `
      attribute vec4 ends, timing;
      attribute float category;
      uniform float elapsed, weight, selected;
      uniform vec2 viewport;
      varying float side, progress, kind, age, t, span, glow, width, temporary, live;
      void main() {
        vec4 a = projectionMatrix * modelViewMatrix * vec4(ends.x, .125, ends.y, 1.);
        vec4 b = projectionMatrix * modelViewMatrix * vec4(ends.z, .125, ends.w, 1.);
        vec2 heading = (b.xy/b.w - a.xy/a.w) * viewport / 2.;
        span = length(heading);
        vec2 perpendicular = vec2(-heading.y, heading.x) / max(span, .0001);
        age = elapsed - timing.x;
        progress = clamp(age / timing.y, 0., 1.);
        t = position.x;
        side = position.y;
        kind = category;
        live = 1. - smoothstep(timing.y, timing.y + .32, age);
        glow = 1. - step(.25, abs(selected - timing.w));
        temporary = timing.z;
        width = weight * (kind > 4.5 ? 1.5 : (kind > 1.5 ? 1.18 : 1.));
        vec4 p = mix(a, b, t);
        p.xy += 2. * perpendicular * side * width * p.w / viewport;
        gl_Position = p;
      }`,
    fragmentShader: `
      uniform vec3 palette[6];
      uniform float dim;
      varying float side, progress, kind, age, t, span, glow, width, temporary, live;
      float paletteOpacity(float category) {
        if (category < .5) return .54;
        if (category < 1.5) return .88;
        if (category < 2.5) return .96;
        if (category < 3.5) return .91;
        return category < 4.5 ? .69 : .91;
      }
      void main() {
        if (age < 0. || t > progress || (temporary > .5 && live < .01)) discard;
        vec3 ink = palette[int(kind + .5)];
        vec3 tipColor = mix(vec3(1., .97, .87), vec3(.82,.95,1.), step(3.5,kind));
        float tail = clamp(span * .42, width * 2.3, width * 15.);
        float behind = (progress - t) * span;
        float streak = live * (1. - smoothstep(0., tail, behind));
        float tip = live * exp(-behind / max(1., width * .62));
        float core = exp(-side * side * 40.);
        float halo = exp(-side * side * 4.);
        float base = paletteOpacity(kind);
        float arrowLength = min(width * 1.36, span * .36);
        float arrowT = (1. - t) * span / max(arrowLength, .01);
        float arrowEdge = .576 * arrowT;
        float antialias = max(fwidth(side), .03);
        float arrow = (1. - smoothstep(arrowEdge - antialias / 2., arrowEdge + antialias / 2., abs(side)))
            * (1. - smoothstep(.90, 1., arrowT)) * step(.999, progress);
        float glowHalo = kind > 4.5 ? .25 : .15;
        float trail = (core + halo * glowHalo) * base * dim * (1. - .22 * streak);
        float alpha = max(trail, arrow * base * dim);
        alpha += streak * (core * .69 + halo * .74) + glow * (core + halo * .2) * .42;
        float light = max(tip * .96, max(streak * (kind < .5 ? .12 : .42), glow * .29));
        gl_FragColor = vec4(mix(ink, tipColor, light), clamp(alpha, 0., 1.));
        #include <colorspace_fragment>
      }`,
  });
  const mesh = new THREE.Mesh(panelGeometry(events), material);
  mesh.frustumCulled = false;
  mesh.renderOrder = 4;
  return mesh;
}

function buildLights(events) {
  const points = new THREE.BufferGeometry();
  points.setAttribute('position', new THREE.Float32BufferAttribute(events.flatMap((event) =>
    [event.start[0], TRACK_Y, event.start[1], event.end[0], TRACK_Y, event.end[1]]), 3));
  points.setAttribute('timing', new THREE.Float32BufferAttribute(events.flatMap((event) => [
    event.birth, event.duration, 0, Number(event.shootout),
    event.birth, event.duration, 1, Number(event.shootout),
  ]), 4));
  points.setAttribute('kind', new THREE.Float32BufferAttribute(events.flatMap((e) => [e.category, e.category]), 1));
  const material = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false,
    uniforms: {
      elapsed: { value: 0 }, dim: { value: 1 }, size: { value: 1 },
      palette: { value: TRACK_COLORS.map(color) },
    },
    vertexShader: `
      uniform float elapsed, size;
      attribute vec4 timing;
      attribute float kind;
      varying float life, base, ring, shade;
      void main() {
        float destination = timing.z;
        float age = elapsed - timing.x - destination * timing.y;
        float goal = step(4.5, kind);
        float fadeTime = .43 + .76 * destination * goal;
        life = (1. - smoothstep(0., fadeTime, age)) * step(0., age);
        base = max(1. - destination, .94 * goal) * step(0., age) * (1. - timing.w);
        ring = destination * goal * clamp(age / fadeTime, 0., 1.);
        shade = kind;
        gl_PointSize = size * (.66 + .21 * goal + .34 * life + 3.4 * ring * life + 1.4 * goal * life);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
      }`,
    fragmentShader: `
      uniform float dim;
      uniform vec3 palette[6];
      varying float life, base, ring, shade;
      void main() {
        float r = length(gl_PointCoord - vec2(.5)) * 2.;
        float point = exp(-r*r*29.);
        float halo = exp(-r*r*6.);
        float ripple = exp(-pow((r - ring) * 13., 2.)) * smoothstep(.04,.24,ring);
        vec3 ink = palette[int(shade + .5)];
        float alpha = base * dim * point * (shade < .5 ? .39 : .78)
          + life * (point*.9 + halo*.36 + ripple*.55);
        gl_FragColor = vec4(mix(ink, vec3(1.), life*.63), min(1.,alpha));
        #include <colorspace_fragment>
      }`,
  });
  const lights = new THREE.Points(points, material);
  lights.renderOrder = 5;
  return lights;
}

export function createScene(host, records, poster, capture, onFailure, invalidate, onHover) {
  const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, preserveDrawingBuffer: capture });
  renderer.setClearColor(0, 0);
  renderer.setPixelRatio(poster ? 1 : Math.min(window.devicePixelRatio, 1.6));
  renderer.domElement.setAttribute('aria-hidden', 'true');
  renderer.domElement.addEventListener('webglcontextlost', onFailure, { once: true });
  host.append(renderer.domElement);
  const scene = new THREE.Scene();
  const pitch = makePitch();
  const web = buildWeb(records);
  const lights = buildLights(records);
  scene.add(pitch, web, lights);
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 1, 440);
  // With -Z as screen up, positive world X projects exactly to the right.
  camera.position.set(0, 160, 0);
  camera.up.set(0, 0, -1);
  camera.lookAt(0, 0, 0);
  const controls = new OrbitControls(camera, host);
  controls.enablePan = false;
  controls.enableRotate = false;
  controls.enableDamping = false;
  controls.minZoom = .74;
  controls.maxZoom = 2.6;
  const arrow = host.parentElement.querySelector('.attack');
  const goalLabels = host.parentElement.querySelector('.goal-labels');
  const matchGoals = records.filter((record) => record.goal && !record.shootout);
  const start = new THREE.Vector3();
  const end = new THREE.Vector3();
  let interacting = false;
  let elapsed = 0;
  let selection = -1;

  function fit() {
    const width = host.clientWidth;
    const height = host.clientHeight;
    if (!width || !height) return;
    const size = renderer.getSize(new THREE.Vector2());
    if (size.x !== width || size.y !== height) renderer.setSize(width, height);
    web.material.uniforms.viewport.value.set(width, height);
    web.material.uniforms.weight.value = poster ? 15.8 : 5.66;
    const aspect = width / height;
    const mobile = width <= 720;
    const fittedHeight = mobile ? Math.max(78, 116 / aspect) : Math.max(77, 151 / aspect);
    camera.left = -fittedHeight * aspect / 2;
    camera.right = -camera.left;
    camera.top = fittedHeight / 2;
    camera.bottom = -camera.top;
    camera.updateProjectionMatrix();
    lights.material.uniforms.size.value = (poster ? 23 : 8.5) * renderer.getPixelRatio();
    invalidate();
  }

  function positionArrow(fade) {
    camera.updateMatrixWorld();
    start.copy(ARROW_START).project(camera);
    end.copy(ARROW_END).project(camera);
    const width = host.clientWidth;
    const height = host.clientHeight;
    const x = (start.x + 1) * width / 2;
    const y = (1 - start.y) * height / 2;
    const dx = (end.x - start.x) * width / 2;
    const dy = (start.y - end.y) * height / 2;
    const span = Math.hypot(dx, dy);
    arrow.hidden = fade < .21 || span < 20 ||
      [start, end].some((point) => Math.abs(point.x) > .96 || Math.abs(point.y) > .97);
    if (arrow.hidden) return;
    arrow.style.opacity = fade;
    arrow.style.width = `${span}px`;
    arrow.style.transform = `translate(${x}px, ${y}px) rotate(${Math.atan2(dy, dx)}rad)`;
  }

  function positionGoalLabels() {
    if (!poster) return;
    goalLabels.removeAttribute('hidden');
    matchGoals.forEach((goal, i) => {
      const width = host.clientWidth;
      const height = host.clientHeight;
      end.set(goal.end[0], TRACK_Y, goal.end[1]).project(camera);
      const x = (1 + end.x) * width / 2;
      const y = (1 - end.y) * height / 2;
      const elbowY = y + (i === 0 ? 82 : -82);
      const labelX = x + 110;
      const group = goalLabels.children[i];
      group.querySelector('path').setAttribute('d', `M${x},${y} L${x + 84},${elbowY} h17`);
      const label = group.querySelector('text');
      label.setAttribute('x', labelX);
      label.setAttribute('y', elbowY + 9);
    });
  }

  function reset() {
    camera.zoom = 1;
    camera.updateProjectionMatrix();
    invalidate();
  }

  controls.addEventListener('change', invalidate);
  controls.addEventListener('start', () => { interacting = true; });
  controls.addEventListener('end', () => { interacting = false; });
  host.addEventListener('keydown', (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    if (!['+', '=', '-'].includes(event.key)) return;
    event.preventDefault();
    camera.zoom = THREE.MathUtils.clamp(
      camera.zoom * (event.key === '-' ? 1 / 1.15 : 1.15), controls.minZoom, controls.maxZoom);
    camera.updateProjectionMatrix();
    invalidate();
  });
  function clearHover() {
    if (selection < 0) return;
    selection = -1;
    onHover(null);
    invalidate();
  }

  function hover(event) {
    if (poster || interacting || event.pointerType === 'touch') return;
    const rect = host.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    const toScreen = (point, vector) => {
      vector.set(point[0], TRACK_Y, point[1]).project(camera);
      vector.set((vector.x + 1) * rect.width / 2, (1 - vector.y) * rect.height / 2, 0);
    };
    let nearest = -1;
    let distance = 7;
    for (let i = records.length - 1; i >= 0; i--) {
      const record = records[i];
      if (record.shootout || record.birth >= elapsed) continue;
      toScreen(record.start, start);
      toScreen(record.end, end);
      end.lerp(start, 1 - Math.min(1, (elapsed - record.birth) / record.duration));
      const dx = end.x - start.x, dy = end.y - start.y;
      const length = Math.hypot(dx, dy);
      const fraction = THREE.MathUtils.clamp(((x-start.x)*dx + (y-start.y)*dy) / Math.max(1, length**2), 0, 1);
      const gap = Math.hypot(x - start.x - dx * fraction, y - start.y - dy * fraction);
      if (gap < distance) {
        nearest = i;
        distance = gap;
      }
    }
    if (nearest < 0) {
      clearHover();
      return;
    }
    selection = nearest;
    onHover(records[nearest], x, y);
    invalidate();
  }
  host.addEventListener('pointermove', hover);
  host.addEventListener('pointerleave', clearHover);
  controls.addEventListener('start', clearHover);

  const observer = new ResizeObserver(fit);
  observer.observe(host);
  fit();
  reset();
  return {
    reset, clearHover,
    render(time, goal) {
      elapsed = time;
      const fade = THREE.MathUtils.smoothstep(time, .15, 2.8);
      const dim = goal ? 1 - .29 * Math.sin(Math.PI * THREE.MathUtils.clamp(
        (time - goal.birth + .35) / 2.2, 0, 1)) : 1;
      positionArrow(fade);
      positionGoalLabels();
      pitch.visible = fade > 0;
      pitch.userData.fade.value = fade;
      pitch.traverse((object) => {
        if (object.material) object.material.opacity = object.userData.opacity * fade;
      });
      const flash = goal ? Math.max(0, 1 - (time - goal.arrival) / .88) * Number(time >= goal.arrival) : 0;
      const frame = pitch.userData.attackGoal.material;
      frame.color.set(MARKINGS).lerp(color('#dcf4ff'), flash);
      web.material.uniforms.elapsed.value = elapsed;
      web.material.uniforms.dim.value = dim;
      web.material.uniforms.selected.value = selection;
      lights.material.uniforms.elapsed.value = elapsed;
      lights.material.uniforms.dim.value = dim;
      renderer.render(scene, camera);
    },
    dispose() {
      observer.disconnect();
      arrow.hidden = true;
      host.removeEventListener('pointermove', hover);
      host.removeEventListener('pointerleave', clearHover);
      controls.dispose();
      renderer.dispose();
      renderer.domElement.remove();
    },
  };
}
