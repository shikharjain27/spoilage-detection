/**
 * Procedural 3D Banana Hand (Three.js 0.160.0)
 * Implements Section 7 of design-spec.md: 4-finger crescent hand on shared crown,
 * 5-ridged TubeGeometry with organic taper, RoomEnvironment PMREM, and continuous
 * ripeness shader uniform uRipe in [0, 3].
 */

import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

function createSpeckleTexture() {
  const size = 512;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");

  // Clear transparent (alpha = threshold)
  ctx.clearRect(0, 0, size, size);

  // Deterministic pseudo-random generator for consistent speckles
  let seed = 42;
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296;
    return seed / 4294967296;
  };

  // ~420 small dots (radius 1 to 5 px)
  for (let i = 0; i < 420; i++) {
    const x = rand() * size;
    const y = rand() * size;
    const r = 1 + rand() * 4;
    const threshold = 0.05 + rand() * 0.9;
    ctx.fillStyle = `rgba(59, 38, 22, ${threshold.toFixed(3)})`;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
  }

  // ~40 larger blotches (radius 8 to 18 px)
  for (let i = 0; i < 40; i++) {
    const x = rand() * size;
    const y = rand() * size;
    const r = 8 + rand() * 10;
    const threshold = 0.4 + rand() * 0.55;
    ctx.fillStyle = `rgba(59, 38, 22, ${(threshold * 0.5).toFixed(3)})`;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(2, 1);
  return tex;
}

function buildTaperedBananaGeometry(length) {
  const s = length / 28.0;
  const pts = [
    new THREE.Vector3(-12 * s, 9 * s, 0),
    new THREE.Vector3(-5 * s, 1.5 * s, 0),
    new THREE.Vector3(2 * s, -1.2 * s, 0),
    new THREE.Vector3(9 * s, 1.8 * s, 0),
    new THREE.Vector3(14 * s, 7.5 * s, 0),
  ];
  const curve = new THREE.CatmullRomCurve3(pts);
  const tubularSegments = 64;
  const radialSegments = 5; // 5 ridges of a real banana
  const geom = new THREE.TubeGeometry(curve, tubularSegments, 2.4, radialSegments, false);

  const pos = geom.attributes.position;
  const ringStride = radialSegments + 1;

  for (let i = 0; i <= tubularSegments; i++) {
    const t = i / tubularSegments;
    const center = curve.getPointAt(t);
    const taper = 0.45 + 0.55 * Math.pow(Math.sin(Math.PI * t), 0.7);
    for (let j = 0; j < ringStride; j++) {
      const idx = i * ringStride + j;
      const vx = pos.getX(idx) - center.x;
      const vy = pos.getY(idx) - center.y;
      const vz = pos.getZ(idx) - center.z;
      pos.setXYZ(idx, center.x + vx * taper, center.y + vy * taper, center.z + vz * taper);
    }
  }

  geom.computeVertexNormals();
  return { geom, curve };
}

export function createBananaScene(canvasEl, options = {}) {
  const renderer = new THREE.WebGLRenderer({ canvas: canvasEl, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1;
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

  const camera = new THREE.PerspectiveCamera(40, 1, 1, 200);
  const isSmall = (options.width || window.innerWidth) < 650;
  camera.position.set(0, 0.6, isSmall ? 70 : 84);

  scene.add(new THREE.AmbientLight(0xffffff, 0.45));
  const dirLight = new THREE.DirectionalLight(0xffffff, 0.6);
  dirLight.position.set(-30, 40, 60);
  scene.add(dirLight);

  const group = new THREE.Group();
  const groupMouse = new THREE.Group();
  const hand = new THREE.Group();
  hand.rotation.z = -0.35;
  hand.scale.setScalar(0.85);

  scene.add(group);
  group.add(groupMouse);
  groupMouse.add(hand);

  const uRipe = { value: 0.0 };
  const speckleTex = createSpeckleTexture();

  const skinMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color("#86B53C"),
    roughness: 0.5,
    metalness: 0.02,
    envMapIntensity: 1.0,
  });

  skinMat.onBeforeCompile = (shader) => {
    shader.uniforms.uRipe = uRipe;
    shader.uniforms.uSpeckle = { value: speckleTex };

    shader.vertexShader = shader.vertexShader.replace(
      "#include <common>",
      `#include <common>
       varying vec2 vBananaUv;`
    );
    shader.vertexShader = shader.vertexShader.replace(
      "#include <uv_vertex>",
      `#include <uv_vertex>
       vBananaUv = uv;`
    );

    shader.fragmentShader = shader.fragmentShader.replace(
      "#include <common>",
      `#include <common>
       uniform float uRipe;
       uniform sampler2D uSpeckle;
       varying vec2 vBananaUv;`
    );
    shader.fragmentShader = shader.fragmentShader.replace(
      "#include <color_fragment>",
      `#include <color_fragment>
       vec3 colFresh = vec3(0.525, 0.710, 0.235);    // #86B53C
       vec3 colRipe = vec3(0.953, 0.788, 0.227);     // #F3C93A
       vec3 colOver = vec3(0.914, 0.710, 0.173);     // #E9B52C
       vec3 colSpoil = vec3(0.353, 0.227, 0.141);    // #5A3A24

       vec3 baseSkin = mix(colFresh, colRipe, smoothstep(0.0, 1.0, uRipe));
       baseSkin = mix(baseSkin, colOver, smoothstep(1.0, 2.0, uRipe));
       baseSkin = mix(baseSkin, colSpoil, smoothstep(2.3, 3.0, uRipe) * 0.85);

       vec4 sp = texture2D(uSpeckle, vBananaUv);
       float thresh = smoothstep(1.2, 3.0, uRipe);
       float dotMask = step(0.02, sp.a) * smoothstep(thresh - 0.15, thresh + 0.05, 1.0 - sp.a);
       float showDots = sp.a > 0.02 && (1.0 - sp.a) < thresh ? 1.0 : 0.0;
       baseSkin = mix(baseSkin, vec3(0.231, 0.149, 0.086), showDots * 0.85);
       diffuseColor.rgb = baseSkin;`
    );
  };

  const stalkMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color("#7FA23A"),
    roughness: 0.65,
    envMapIntensity: 0.8,
  });

  const tipMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color("#2B2118"),
    roughness: 0.8,
  });

  const fingerLengths = [28, 30, 30, 27];
  const zOffsets = [-3.2, -1.1, 1.1, 3.2];
  const yAngles = [-9, -3, 3, 9].map((deg) => (deg * Math.PI) / 180);

  fingerLengths.forEach((len, idx) => {
    const fingerGroup = new THREE.Group();
    fingerGroup.position.z = zOffsets[idx];
    fingerGroup.rotation.y = yAngles[idx];

    const { geom, curve } = buildTaperedBananaGeometry(len);
    const mesh = new THREE.Mesh(geom, skinMat);
    fingerGroup.add(mesh);

    // Tip sphere at t = 1
    const tipPos = curve.getPointAt(1.0);
    const tipMesh = new THREE.Mesh(new THREE.SphereGeometry(0.7, 12, 12), tipMat);
    tipMesh.position.copy(tipPos);
    fingerGroup.add(tipMesh);

    // Stalk continuing start tangent at t = 0
    const startPos = curve.getPointAt(0.0);
    const tangent = curve.getTangentAt(0.0);
    const stalk = new THREE.Mesh(new THREE.CylinderGeometry(0.9, 1.1, 5, 12), stalkMat);
    stalk.position.copy(startPos).addScaledVector(tangent, -2.2);
    stalk.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), tangent);
    fingerGroup.add(stalk);

    hand.add(fingerGroup);
  });

  // Shared crown joining the four stalks
  const crown = new THREE.Mesh(new THREE.CylinderGeometry(2.6, 3.0, 3.5, 16), stalkMat);
  crown.position.set(-14.5, 11.5, 0);
  crown.rotation.z = 0.6;
  hand.add(crown);

  // Center the hand slightly
  hand.position.set(-1.5, -2.0, 0);

  const stalkColors = [
    new THREE.Color("#7FA23A"),
    new THREE.Color("#7A8B3A"),
    new THREE.Color("#7A7A2E"),
    new THREE.Color("#4A3A20"),
  ];

  function setRipeness(r) {
    const clamped = Math.max(0, Math.min(3, r));
    uRipe.value = clamped;
    const i0 = Math.min(2, Math.floor(clamped));
    const frac = clamped - i0;
    stalkMat.color.copy(stalkColors[i0]).lerp(stalkColors[i0 + 1], frac);
  }

  function resize(sizePx) {
    renderer.setSize(sizePx, sizePx, false);
    camera.aspect = 1;
    camera.updateProjectionMatrix();
  }

  function render() {
    renderer.render(scene, camera);
  }

  return {
    renderer,
    scene,
    camera,
    group,
    groupMouse,
    hand,
    setRipeness,
    resize,
    render,
    dispose() {
      pmrem.dispose();
      renderer.dispose();
    },
  };
}
