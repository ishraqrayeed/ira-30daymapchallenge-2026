import * as THREE from './vendor/three.module.js';

const W = 1000;
const H = 600;
const D = Math.PI / 180;
const TOP = 80 * D;
const BOTTOM = -60 * D;
const RADIUS = 261;
const mercatorY = latitude => Math.asinh(Math.tan(latitude));
const mix = (a, b, t) => a + (b - a) * t;

export function createGlobe(host, geography, colors) {
  const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.domElement.setAttribute('aria-hidden', 'true');
  host.replaceChildren(renderer.domElement);

  const camera = new THREE.OrthographicCamera(-W / 2, W / 2, H / 2, -H / 2, 1, 3200);
  const scene = new THREE.Scene();
  const columns = 128;
  const rows = 80;
  const surface = new THREE.PlaneGeometry(1, 1, columns, rows);
  const positions = surface.attributes.position;
  const uv = surface.attributes.uv;
  positions.setUsage(THREE.DynamicDrawUsage);
  uv.setUsage(THREE.DynamicDrawUsage);

  const textures = new Map();
  function texture(meridian) {
    if (textures.has(meridian)) return textures.get(meridian);
    const canvas = document.createElement('canvas');
    canvas.width = 4096;
    canvas.height = 2048;
    const context = canvas.getContext('2d');
    const projection = d3.geoEquirectangular()
      .rotate([-meridian, 0]).scale(canvas.width / (2 * Math.PI))
      .translate([canvas.width / 2, canvas.height / 2]).precision(.2);
    const path = d3.geoPath(projection, context);
    context.fillStyle = colors.ocean;
    context.fillRect(0, 0, canvas.width, canvas.height);
    for (const name of ['land', 'russia']) {
      context.beginPath();
      path(geography[name]);
      context.fillStyle = colors[name];
      context.fill();
    }
    const map = new THREE.CanvasTexture(canvas);
    map.colorSpace = THREE.SRGBColorSpace;
    map.wrapS = THREE.RepeatWrapping;
    map.anisotropy = Math.min(renderer.capabilities.getMaxAnisotropy(), 4);
    textures.set(meridian, map);
    return map;
  }

  const roundness = { value: 0 };
  const material = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide });
  material.onBeforeCompile = shader => {
    shader.uniforms.roundness = roundness;
    shader.vertexShader = 'varying vec3 globeDirection;\n' + shader.vertexShader.replace(
      '#include <project_vertex>',
      '#include <project_vertex>\nglobeDirection = (modelViewMatrix * vec4(position, 0.0)).xyz;'
    );
    shader.fragmentShader = 'varying vec3 globeDirection;\nuniform float roundness;\n' +
      shader.fragmentShader.replace('#include <opaque_fragment>', `
      vec3 normal = normalize(globeDirection);
      float light = clamp(dot(normal, normalize(vec3(-0.38, 0.44, 1.0))), 0.0, 1.0);
      outgoingLight *= mix(1.0, 0.77 + 0.25 * light, smoothstep(0.55, 1.0, roundness));
      #include <opaque_fragment>
    `);
  };
  const mesh = new THREE.Mesh(surface, material);
  mesh.frustumCulled = false;
  scene.add(mesh);

  let previousFold;
  let previousMeridian;
  let previousWidth;
  let previousHeight;
  function draw(fold, meridian, longitude, latitude) {
    const width = host.clientWidth;
    const height = host.clientHeight;
    if (!width || !height) return;
    if (width !== previousWidth || height !== previousHeight) {
      renderer.setSize(width, height, false);
      previousWidth = width;
      previousHeight = height;
    }
    if (meridian !== previousMeridian) {
      material.map = texture(meridian);
      material.needsUpdate = true;
      previousMeridian = meridian;
    }

    if (fold !== previousFold) {
      const scale = mix(W / (2 * Math.PI), RADIUS, fold);
      const top = mercatorY(TOP);
      const bottom = mercatorY(BOTTOM);
      for (let row = 0; row <= rows; row++) {
        const fraction = row / rows;
        const mapY = mix(top, bottom, fraction);
        const phi = mix(Math.atan(Math.sinh(mapY)), (0.5 - fraction) * Math.PI, fold);
        const ring = mix(1, Math.cos(phi), fold);

        for (let column = 0; column <= columns; column++) {
          const u = column / columns;
          const lambda = (u - .5) * 2 * Math.PI;
          const angle = lambda * fold;
          // Bend each row around a cylinder, then shrink its radius toward the poles.
          const x = fold ? ring * Math.sin(angle) / fold : lambda;
          const z = fold ? ring * (Math.cos(angle) - 1) / fold + fold * ring : 0;
          const y = mix((.5 - fraction) * H / scale, Math.sin(phi), fold);
          const index = row * (columns + 1) + column;
          positions.setXYZ(index, x * scale, y * scale, z * scale);
          uv.setXY(index, u, .5 + phi / Math.PI);
        }
      }
      positions.needsUpdate = true;
      uv.needsUpdate = true;
      roundness.value = fold;
      previousFold = fold;
    }
    const lambda = (longitude - meridian) * D;
    const phi = latitude * D;
    camera.position.set(
      1500 * Math.sin(lambda) * Math.cos(phi),
      1500 * Math.sin(phi),
      1500 * Math.cos(lambda) * Math.cos(phi)
    );
    camera.lookAt(0, 0, 0);
    renderer.render(scene, camera);
  }

  return { draw };
}
