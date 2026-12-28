import {
  AdditiveBlending,
  BufferAttribute,
  BufferGeometry,
  CanvasTexture,
  Color,
  DirectionalLight,
  DoubleSide,
  ExtrudeGeometry,
  HalfFloatType,
  Group,
  MathUtils,
  Mesh,
  MeshBasicMaterial,
  MeshPhysicalMaterial,
  MeshStandardMaterial,
  NormalBlending,
  Path,
  PerspectiveCamera,
  PlaneGeometry,
  PMREMGenerator,
  Points,
  PointsMaterial,
  Scene,
  Shape,
  ShapeGeometry,
  SRGBColorSpace,
  Vector2,
  WebGLRenderer,
  WebGLRenderTarget,
} from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";

// A stack of glass resumes. A brass gate sweeps through it, each sheet lights as it is read,
// and the strongest one rises out of the stack. Tuned for a dedicated GPU: full frame rate,
// 4x antialiasing and bloom.

const SHEETS = 9;
const GAP = 0.5;
const PICK = 5;
const W = 2.1;
const H = 2.97;
const DUST = 420;

const THEMES = {
  dark: { glass: "#6fb4be", ink: "#c9eef2", pick: "#f2c884", gate: "#d9a24c", body: 0.055, inkBase: 0.13, edge: 0.34, bloom: 0.42, dust: 0.5 },
  light: { glass: "#7fb9c2", ink: "#0b5560", pick: "#a86a14", gate: "#c08a3a", body: 0.13, inkBase: 0.16, edge: 0.4, bloom: 0, dust: 0.35 },
};

function roundedRect(target, w, h, r) {
  const x = w / 2;
  const y = h / 2;
  target.moveTo(-x + r, -y);
  target.lineTo(x - r, -y);
  target.quadraticCurveTo(x, -y, x, -y + r);
  target.lineTo(x, y - r);
  target.quadraticCurveTo(x, y, x - r, y);
  target.lineTo(-x + r, y);
  target.quadraticCurveTo(-x, y, -x, y - r);
  target.lineTo(-x, -y + r);
  target.quadraticCurveTo(-x, -y, -x + r, -y);
  return target;
}

/** Resume-like layout in white bars. No words, so nothing competes with the real interface. */
function resumeTexture(seed) {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 724;
  const ctx = canvas.getContext("2d");
  let state = seed * 7919 + 13;
  const random = () => (state = (state * 16807) % 2147483647) / 2147483647;
  const bar = (x, y, w, h, alpha) => {
    ctx.fillStyle = `rgba(255,255,255,${alpha})`;
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, h / 2);
    ctx.fill();
  };
  ctx.fillStyle = "rgba(255,255,255,.75)";
  ctx.beginPath();
  ctx.arc(92, 96, 38, 0, Math.PI * 2);
  ctx.fill();
  bar(156, 68, 170 + random() * 90, 20, 1);
  bar(156, 106, 120 + random() * 60, 11, 0.6);
  let y = 184;
  for (let section = 0; section < 4; section += 1) {
    bar(54, y, 90 + random() * 60, 13, 0.95);
    y += 34;
    for (let line = 0; line < 3; line += 1) {
      bar(54, y, (line === 2 ? 170 : 310) + random() * 90, 8, 0.5);
      y += 22;
    }
    y += 30;
  }
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  texture.anisotropy = 4;
  return texture;
}

/** The page's own gradient, repainted inside the scene so bloom has real colour to spill onto. */
function paintBackground(canvas) {
  const css = getComputedStyle(document.documentElement);
  const { width: w, height: h } = canvas;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.fillStyle = css.getPropertyValue("--page");
  ctx.fillRect(0, 0, w, h);
  const glow = (name, x, y, rx, ry) => {
    ctx.save();
    ctx.translate(x * w, y * h);
    ctx.scale(rx * w, ry * h);
    const color = new Color(css.getPropertyValue(name).trim()).getStyle();
    const gradient = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
    for (let i = 0; i <= 8; i += 1) {
      const alpha = (1 - i / 8) ** 1.7;
      gradient.addColorStop(i / 8, color.replace("rgb(", "rgba(").replace(")", `,${alpha})`));
    }
    ctx.fillStyle = gradient;
    ctx.fillRect(-1, -1, 2, 2);
    ctx.restore();
  };
  glow("--glow-a", 0.08, 0.02, 0.5, 0.62);
  glow("--glow-b", 0.98, 0.96, 0.44, 0.6);
  // A trace of grain stops the dark gradient from banding.
  const image = ctx.getImageData(0, 0, w, h);
  for (let i = 0; i < image.data.length; i += 4) {
    const grain = (Math.random() - 0.5) * 3;
    for (let c = 0; c < 3; c += 1) image.data[i + c] += grain;
  }
  ctx.putImageData(image, 0, 0);
}

export function createResumeScene(canvas) {
  const renderer = new WebGLRenderer({ canvas, powerPreference: "high-performance" });
  const pixelRatio = Math.min(window.devicePixelRatio, 2);
  renderer.setPixelRatio(pixelRatio);

  const scene = new Scene();
  const pmrem = new PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  const environment = pmrem.fromScene(room, 0.04);
  scene.environment = environment.texture;
  const backgroundCanvas = document.createElement("canvas");
  backgroundCanvas.width = 960;
  backgroundCanvas.height = 600;
  const background = new CanvasTexture(backgroundCanvas);
  background.colorSpace = SRGBColorSpace;
  scene.background = background;
  room.dispose();
  pmrem.dispose();

  const camera = new PerspectiveCamera(32, 1, 0.1, 60);
  camera.position.z = 13;
  const key = new DirectionalLight("#ffffff", 1.6);
  key.position.set(-4, 6, 8);
  scene.add(key);

  const stack = new Group();
  scene.add(stack);

  const sheetGeometry = new ExtrudeGeometry(roundedRect(new Shape(), W, H, 0.13), {
    depth: 0.022,
    bevelEnabled: true,
    bevelSize: 0.012,
    bevelThickness: 0.012,
    bevelSegments: 2,
    curveSegments: 10,
  });
  const rim = roundedRect(new Shape(), W + 0.03, H + 0.03, 0.14);
  rim.holes.push(roundedRect(new Path(), W, H, 0.125));
  const rimGeometry = new ShapeGeometry(rim, 12);
  const inkGeometry = new PlaneGeometry(W, H);
  const sheets = Array.from({ length: SHEETS }, (_, index) => {
    const glass = new MeshPhysicalMaterial({
      transparent: true,
      roughness: 0.08,
      iridescence: 0.7,
      iridescenceIOR: 1.4,
      metalness: 0,
      clearcoat: 1,
      clearcoatRoughness: 0.08,
      side: DoubleSide,
      depthWrite: false,
    });
    const ink = new MeshBasicMaterial({
      map: resumeTexture(index + 1),
      transparent: true,
      depthWrite: false,
      side: DoubleSide,
    });
    const group = new Group();
    const text = new Mesh(inkGeometry, ink);
    text.position.z = 0.045;
    const edge = new MeshBasicMaterial({ transparent: true, depthWrite: false, side: DoubleSide });
    const outline = new Mesh(rimGeometry, edge);
    outline.position.z = 0.04;
    group.add(new Mesh(sheetGeometry, glass), text, outline);
    group.position.z = (index - (SHEETS - 1) / 2) * GAP;
    stack.add(group);
    return { group, glass, ink, edge, z: group.position.z, glow: 0, picked: index === PICK };
  });

  const frame = roundedRect(new Shape(), W + 0.86, H + 0.86, 0.32);
  frame.holes.push(roundedRect(new Path(), W + 0.74, H + 0.74, 0.27));
  const gateGeometry = new ExtrudeGeometry(frame, {
    depth: 0.07,
    bevelEnabled: true,
    bevelSize: 0.012,
    bevelThickness: 0.012,
    bevelSegments: 3,
    curveSegments: 18,
  });
  const gateMaterial = new MeshStandardMaterial({ metalness: 1, roughness: 0.2 });
  const veilGeometry = new PlaneGeometry(W + 0.74, H + 0.74);
  const veilMaterial = new MeshBasicMaterial({ transparent: true, opacity: 0.045, depthWrite: false, side: DoubleSide });
  const gate = new Group();
  gate.add(new Mesh(gateGeometry, gateMaterial), new Mesh(veilGeometry, veilMaterial));
  stack.add(gate);

  // Dust drifting in the light, spread well beyond the stack for depth.
  const dustGeometry = new BufferGeometry();
  const dustPositions = new Float32Array(DUST * 3);
  for (let i = 0; i < DUST; i += 1) {
    dustPositions.set([(Math.random() - 0.5) * 17, (Math.random() - 0.5) * 9, (Math.random() - 0.5) * 9], i * 3);
  }
  dustGeometry.setAttribute("position", new BufferAttribute(dustPositions, 3));
  const sprite = document.createElement("canvas");
  sprite.width = sprite.height = 64;
  const spriteContext = sprite.getContext("2d");
  const falloff = spriteContext.createRadialGradient(32, 32, 0, 32, 32, 32);
  falloff.addColorStop(0, "rgba(255,255,255,1)");
  falloff.addColorStop(1, "rgba(255,255,255,0)");
  spriteContext.fillStyle = falloff;
  spriteContext.fillRect(0, 0, 64, 64);
  const dustTexture = new CanvasTexture(sprite);
  const dustMaterial = new PointsMaterial({ map: dustTexture, size: 0.05, transparent: true, depthWrite: false });
  const dust = new Points(dustGeometry, dustMaterial);
  scene.add(dust);

  const target4x = new WebGLRenderTarget(1, 1, { type: HalfFloatType, samples: 4 });
  const composer = new EffectComposer(renderer, target4x);
  const bloom = new UnrealBloomPass(new Vector2(256, 256), 0.4, 0.7, 0.62);
  composer.addPass(new RenderPass(scene, camera));
  composer.addPass(bloom);
  composer.addPass(new OutputPass());

  let theme;
  const base = new Color();
  const accent = new Color();
  const applyTheme = () => {
    const name = document.documentElement.dataset.theme === "light" ? "light" : "dark";
    theme = THEMES[name];
    paintBackground(backgroundCanvas);
    background.needsUpdate = true;
    bloom.enabled = theme.bloom > 0;
    bloom.strength = theme.bloom;
    dustMaterial.color.set(theme.pick);
    dustMaterial.opacity = theme.dust;
    base.set(theme.glass);
    accent.set(theme.pick);
    gateMaterial.color.set(theme.gate);
    veilMaterial.color.set(theme.pick);
    veilMaterial.blending = name === "dark" ? AdditiveBlending : NormalBlending;
    veilMaterial.needsUpdate = true;
    for (const sheet of sheets) {
      sheet.glass.color.copy(sheet.picked ? accent : base);
      sheet.glass.emissive.copy(sheet.picked ? accent : base);
      sheet.ink.color.set(sheet.picked ? theme.pick : theme.ink);
      sheet.edge.color.copy(sheet.ink.color);
    }
  };

  const target = { x: 0, y: 0, scale: 1, turn: -0.72 };
  const pose = { ...target };
  const pointer = { x: 0, y: 0, sx: 0, sy: 0 };
  let route = "/";
  let first = true;

  const place = () => {
    const { innerWidth: width, innerHeight: height } = window;
    const aspect = width / height;
    const halfWidth = Math.tan(MathUtils.degToRad(16)) * 13 * aspect;
    const hero = route === "/";
    const narrow = width < 860;
    target.scale = (hero ? 1.24 : 1.5) * (narrow ? 0.72 : 1);
    target.x = halfWidth * (narrow ? 0.25 : hero ? 0.47 : 0.5);
    target.y = narrow ? -0.6 : hero ? 0.32 : -0.3;
    // Each section of the app looks at the stack from its own side.
    const turn = [...route].reduce((sum, char) => sum + char.charCodeAt(0), 0) % 5;
    target.turn = hero ? -0.62 : -0.86 + turn * 0.13;
    if (first) {
      Object.assign(pose, target, { turn: target.turn - 0.5 });
      first = false;
    }
  };

  const resize = () => {
    renderer.setSize(window.innerWidth, window.innerHeight, false);
    composer.setPixelRatio(pixelRatio);
    composer.setSize(window.innerWidth, window.innerHeight);
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    place();
    if (still()) settle();
  };

  let clock = 2.6;
  const span = ((SHEETS - 1) / 2) * GAP + 0.75;

  const step = (dt) => {
    clock += dt;
    const ease = 1 - Math.exp(-dt * 2.6);
    for (const field of ["x", "y", "scale", "turn"]) pose[field] += (target[field] - pose[field]) * ease;
    pointer.sx += (pointer.x - pointer.sx) * ease;
    pointer.sy += (pointer.y - pointer.sy) * ease;

    stack.position.set(pose.x, pose.y + Math.sin(clock * 0.5) * 0.07, 0);
    stack.scale.setScalar(pose.scale);
    stack.rotation.set(0.2 + pointer.sy * 0.1, pose.turn + pointer.sx * 0.2 + Math.sin(clock * 0.23) * 0.05, 0.05);

    gate.position.z = -Math.cos(clock * 0.42) * span;
    // Behind working pages the light is softer than on the landing page.
    const power = route === "/" ? 0.8 : 0.45;
    for (const sheet of sheets) {
      const distance = Math.abs(gate.position.z - sheet.z);
      sheet.glow += (Math.exp(-distance * distance * 15) - sheet.glow) * (1 - Math.exp(-dt * 7));
      const light = sheet.glow * power;
      sheet.glass.opacity = theme.body + light * 0.12 + (sheet.picked ? 0.07 : 0);
      sheet.glass.emissiveIntensity = light * 0.22;
      sheet.ink.opacity = theme.inkBase + light * 0.6 + (sheet.picked ? 0.2 : 0);
      sheet.edge.opacity = Math.min(1, theme.edge + light * 0.66 + (sheet.picked ? 0.3 : 0));
      if (sheet.picked) {
        const cleared = MathUtils.smoothstep(gate.position.z - sheet.z, 0.1, 1.2);
        sheet.group.position.y = cleared * 0.72;
      }
    }
    dust.rotation.y = clock * 0.012 + pointer.sx * 0.06;
    dust.position.y = Math.sin(clock * 0.11) * 0.35;
    composer.render();
  };

  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  const still = () => reduced.matches || document.documentElement.dataset.motion === "off";
  // A paused scene still has to land in its final pose after a resize, theme or page change.
  const settle = () => {
    Object.assign(pose, target);
    step(0);
  };

  let handle = 0;
  let last = 0;
  const loop = (now) => {
    handle = requestAnimationFrame(loop);
    step(Math.min(0.1, (now - last) / 1000));
    last = now;
  };
  const sync = () => {
    cancelAnimationFrame(handle);
    if (still()) settle();
    else if (!document.hidden) {
      last = performance.now();
      handle = requestAnimationFrame(loop);
    }
  };

  const onPointer = (event) => {
    pointer.x = (event.clientX / window.innerWidth) * 2 - 1;
    pointer.y = (event.clientY / window.innerHeight) * 2 - 1;
  };
  const observer = new MutationObserver(() => {
    applyTheme();
    sync();
  });

  applyTheme();
  resize();
  sync();
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "data-motion"] });
  window.addEventListener("resize", resize);
  window.addEventListener("pointermove", onPointer, { passive: true });
  document.addEventListener("visibilitychange", sync);
  reduced.addEventListener("change", sync);

  return {
    setRoute(next) {
      route = next;
      place();
      if (still()) settle();
    },
    dispose() {
      cancelAnimationFrame(handle);
      observer.disconnect();
      window.removeEventListener("resize", resize);
      window.removeEventListener("pointermove", onPointer);
      document.removeEventListener("visibilitychange", sync);
      reduced.removeEventListener("change", sync);
      for (const sheet of sheets) {
        sheet.ink.map.dispose();
        sheet.ink.dispose();
        sheet.glass.dispose();
        sheet.edge.dispose();
      }
      [
        sheetGeometry, rimGeometry, inkGeometry, gateGeometry, veilGeometry, dustGeometry,
        gateMaterial, veilMaterial, dustMaterial, dustTexture, background, environment,
        ...composer.passes, composer,
      ].forEach((resource) => resource.dispose());
      renderer.dispose();
    },
  };
}
