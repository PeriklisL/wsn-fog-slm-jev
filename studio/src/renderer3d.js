/**
 * Zero-Dependency 3D WebGL & Projected HUD Renderer for WSN-Fog-SLM Studio
 * Renders 3D industrial floorplans, MRM concrete/firewall/steel walls, 2.4 GHz RF heatmaps,
 * multi-hop RPL trees, elevated Fog SLM + 8-slot JEV Cache Ring, Cloud Core, and flying CoAP packets.
 */

import { computeCoojaRssi, rssiToColor } from "./jev_engine.js";

// Minimal 4x4 Matrix Math (Column-major for WebGL)
function mat4Identity() {
  const m = new Float32Array(16);
  m[0] = 1; m[5] = 1; m[10] = 1; m[15] = 1;
  return m;
}

function mat4Perspective(fovRad, aspect, near, far) {
  const f = 1.0 / Math.tan(fovRad * 0.5);
  const nf = 1.0 / (near - far);
  const out = new Float32Array(16);
  out[0] = f / aspect;
  out[5] = f;
  out[10] = (far + near) * nf;
  out[11] = -1;
  out[14] = 2 * far * near * nf;
  return out;
}

function mat4LookAt(eye, target, up) {
  let zx = eye[0] - target[0], zy = eye[1] - target[1], zz = eye[2] - target[2];
  let len = Math.hypot(zx, zy, zz) || 1;
  zx /= len; zy /= len; zz /= len;

  let xx = up[1] * zz - up[2] * zy;
  let xy = up[2] * zx - up[0] * zz;
  let xz = up[0] * zy - up[1] * zx;
  len = Math.hypot(xx, xy, xz) || 1;
  xx /= len; xy /= len; xz /= len;

  const yx = zy * xz - zz * xy;
  const yy = zz * xx - zx * xz;
  const yz = zx * xy - zy * xx;

  const out = new Float32Array(16);
  out[0] = xx; out[1] = yx; out[2] = zx; out[3] = 0;
  out[4] = xy; out[5] = yy; out[6] = zy; out[7] = 0;
  out[8] = xz; out[9] = yz; out[10] = zz; out[11] = 0;
  out[12] = -(xx * eye[0] + xy * eye[1] + xz * eye[2]);
  out[13] = -(yx * eye[0] + yy * eye[1] + yz * eye[2]);
  out[14] = -(zx * eye[0] + zy * eye[1] + zz * eye[2]);
  out[15] = 1;
  return out;
}

function mat4Multiply(a, b) {
  const out = new Float32Array(16);
  for (let c = 0; c < 4; c++) {
    for (let r = 0; r < 4; r++) {
      out[c * 4 + r] =
        a[0 * 4 + r] * b[c * 4 + 0] +
        a[1 * 4 + r] * b[c * 4 + 1] +
        a[2 * 4 + r] * b[c * 4 + 2] +
        a[3 * 4 + r] * b[c * 4 + 3];
    }
  }
  return out;
}

function projectToScreen(vp, wx, wy, wz, width, height) {
  const cx = vp[0] * wx + vp[4] * wy + vp[8] * wz + vp[12];
  const cy = vp[1] * wx + vp[5] * wy + vp[9] * wz + vp[13];
  const cz = vp[2] * wx + vp[6] * wy + vp[10] * wz + vp[14];
  const cw = vp[3] * wx + vp[7] * wy + vp[11] * wz + vp[15];
  if (cw <= 0.05) return null;
  const ndcX = cx / cw;
  const ndcY = cy / cw;
  const ndcZ = cz / cw;
  if (ndcZ < -1.0 || ndcZ > 1.0) return null;
  return {
    x: (ndcX * 0.5 + 0.5) * width,
    y: (-ndcY * 0.5 + 0.5) * height,
    depth: cw,
  };
}

function hexToRgb01(hex) {
  const clean = hex.replace("#", "").slice(0, 6);
  const num = parseInt(clean, 16) || 0;
  return [((num >> 16) & 255) / 255, ((num >> 8) & 255) / 255, (num & 255) / 255];
}

// Procedural Geometry Builder (pos3 + norm3 + color4 = 10 floats per vertex)
class MeshBuilder {
  constructor() {
    this.verts = [];
  }

  clear() {
    this.verts.length = 0;
  }

  pushTri(p1, p2, p3, n, col) {
    const [r, g, b, a] = col;
    this.verts.push(
      p1[0], p1[1], p1[2], n[0], n[1], n[2], r, g, b, a,
      p2[0], p2[1], p2[2], n[0], n[1], n[2], r, g, b, a,
      p3[0], p3[1], p3[2], n[0], n[1], n[2], r, g, b, a
    );
  }

  pushQuad(p1, p2, p3, p4, n, col) {
    this.pushTri(p1, p2, p3, n, col);
    this.pushTri(p1, p3, p4, n, col);
  }

  addBox(cx, cy, cz, sx, sy, sz, col) {
    const hx = sx * 0.5, hy = sy * 0.5, hz = sz * 0.5;
    const x0 = cx - hx, x1 = cx + hx;
    const y0 = cy - hy, y1 = cy + hy;
    const z0 = cz - hz, z1 = cz + hz;

    // Top (+Y)
    this.pushQuad([x0, y1, z0], [x0, y1, z1], [x1, y1, z1], [x1, y1, z0], [0, 1, 0], col);
    // Bottom (-Y)
    this.pushQuad([x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], [0, -1, 0], col);
    // Front (+Z)
    this.pushQuad([x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1], [0, 0, 1], col);
    // Back (-Z)
    this.pushQuad([x1, y0, z0], [x0, y0, z0], [x0, y1, z0], [x1, y1, z0], [0, 0, -1], col);
    // Right (+X)
    this.pushQuad([x1, y0, z1], [x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [1, 0, 0], col);
    // Left (-X)
    this.pushQuad([x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0], [-1, 0, 0], col);
  }

  addCylinder(cx, y0, cz, radius, height, segs, col) {
    const y1 = y0 + height;
    for (let i = 0; i < segs; i++) {
      const a0 = (i / segs) * Math.PI * 2;
      const a1 = ((i + 1) / segs) * Math.PI * 2;
      const c0 = Math.cos(a0), s0 = Math.sin(a0);
      const c1 = Math.cos(a1), s1 = Math.sin(a1);
      const x0 = cx + radius * c0, z0 = cz + radius * s0;
      const x1 = cx + radius * c1, z1 = cz + radius * s1;
      // Side
      this.pushQuad([x0, y0, z0], [x1, y0, z1], [x1, y1, z1], [x0, y1, z0], [(c0 + c1) * 0.5, 0, (s0 + s1) * 0.5], col);
      // Top cap
      this.pushTri([cx, y1, cz], [x0, y1, z0], [x1, y1, z1], [0, 1, 0], col);
    }
  }

  addOctahedron(cx, cy, cz, r, col) {
    const top = [cx, cy + r * 1.15, cz];
    const bot = [cx, cy - r * 1.15, cz];
    const pts = [
      [cx + r, cy, cz],
      [cx, cy, cz + r],
      [cx - r, cy, cz],
      [cx, cy, cz - r],
    ];
    for (let i = 0; i < 4; i++) {
      const pA = pts[i];
      const pB = pts[(i + 1) % 4];
      this.pushTri(top, pB, pA, [0, 0.7, 0.7], col);
      this.pushTri(bot, pA, pB, [0, -0.7, 0.7], col);
    }
  }

  addBeam(p0, p1, thickness, col) {
    const dx = p1[0] - p0[0];
    const dy = p1[1] - p0[1];
    const dz = p1[2] - p0[2];
    const len = Math.hypot(dx, dy, dz);
    if (len < 1e-4) return;

    // Build two perpendicular basis vectors around beam axis
    let ux = -dz, uy = 0, uz = dx;
    let uLen = Math.hypot(ux, uy, uz);
    if (uLen < 1e-4) {
      ux = 1; uy = 0; uz = 0; uLen = 1;
    }
    ux = (ux / uLen) * thickness;
    uy = (uy / uLen) * thickness;
    uz = (uz / uLen) * thickness;

    let vx = dy * uz - dz * uy;
    let vy = dz * ux - dx * uz;
    let vz = dx * uy - dy * ux;
    const vLen = Math.hypot(vx, vy, vz) || 1;
    vx = (vx / vLen) * thickness;
    vy = (vy / vLen) * thickness;
    vz = (vz / vLen) * thickness;

    // Crossed ribbon quads for glowing volumetric 3D beam from any camera angle
    this.pushQuad(
      [p0[0] - ux, p0[1] - uy, p0[2] - uz],
      [p0[0] + ux, p0[1] + uy, p0[2] + uz],
      [p1[0] + ux, p1[1] + uy, p1[2] + uz],
      [p1[0] - ux, p1[1] - uy, p1[2] - uz],
      [0, 1, 0],
      col
    );
    this.pushQuad(
      [p0[0] - vx, p0[1] - vy, p0[2] - vz],
      [p0[0] + vx, p0[1] + vy, p0[2] + vz],
      [p1[0] + vx, p1[1] + vy, p1[2] + vz],
      [p1[0] - vx, p1[1] - vy, p1[2] - vz],
      [0, 1, 0],
      col
    );
  }

  addFlatRing(cx, y, cz, rInner, rOuter, segs, col) {
    for (let i = 0; i < segs; i++) {
      const a0 = (i / segs) * Math.PI * 2;
      const a1 = ((i + 1) / segs) * Math.PI * 2;
      const c0 = Math.cos(a0), s0 = Math.sin(a0);
      const c1 = Math.cos(a1), s1 = Math.sin(a1);
      this.pushQuad(
        [cx + rInner * c0, y, cz + rInner * s0],
        [cx + rOuter * c0, y, cz + rOuter * s0],
        [cx + rOuter * c1, y, cz + rOuter * s1],
        [cx + rInner * c1, y, cz + rInner * s1],
        [0, 1, 0],
        col
      );
    }
  }

  toFloat32Array() {
    return new Float32Array(this.verts);
  }
}

const VS_SRC = `
attribute vec3 aPos;
attribute vec3 aNorm;
attribute vec4 aCol;
uniform mat4 uVP;
varying vec3 vNorm;
varying vec4 vCol;
void main() {
  gl_Position = uVP * vec4(aPos, 1.0);
  vNorm = aNorm;
  vCol = aCol;
}
`;

const FS_SRC = `
precision mediump float;
varying vec3 vNorm;
varying vec4 vCol;
uniform float uUnlit;
void main() {
  if (uUnlit > 0.5) {
    gl_FragColor = vCol;
    return;
  }
  vec3 n = normalize(vNorm);
  vec3 lightDir1 = normalize(vec3(0.45, 0.88, 0.35));
  vec3 lightDir2 = normalize(vec3(-0.55, 0.45, -0.45));
  float diff1 = max(dot(n, lightDir1), 0.0);
  float diff2 = max(dot(n, lightDir2), 0.0) * 0.28;
  float shade = 0.44 + 0.52 * diff1 + diff2;
  gl_FragColor = vec4(vCol.rgb * shade, vCol.a);
}
`;

export class StudioRenderer3D {
  constructor(glCanvas, hudCanvas, onSelectNode) {
    this.glCanvas = glCanvas;
    this.hudCanvas = hudCanvas;
    this.hudCtx = hudCanvas.getContext("2d");
    this.onSelectNode = onSelectNode;

    this.gl = glCanvas.getContext("webgl", { antialias: true, alpha: false });
    this.scenario = null;
    this.showHeatmap = true;
    this.wallXray = false;
    this.showLabels = true;
    this.labelMode = "compact"; // compact | minimal | off

    // Orbit camera state
    this.cam = {
      yaw: -0.62,
      pitch: 0.68,
      dist: 120,
      target: [0, 4, 0],
    };

    this.dragging = false;
    this.dragMode = "orbit";
    this.lastMouse = [0, 0];
    this.mouseDownPos = [0, 0];
    this.hoverScreen = null;
    this.projectedNodes = [];
    this.vpMatrix = mat4Identity();

    this.staticOpaqueCount = 0;
    this.staticWallCount = 0;
    this.heatmapCount = 0;

    if (this.gl) {
      this._initWebGL();
    }
    this._bindEvents();
  }

  _initWebGL() {
    const gl = this.gl;
    const vs = this._compileShader(gl.VERTEX_SHADER, VS_SRC);
    const fs = this._compileShader(gl.FRAGMENT_SHADER, FS_SRC);
    const prog = gl.createProgram();
    gl.attachShader(prog, vs);
    gl.attachShader(prog, fs);
    gl.linkProgram(prog);
    gl.useProgram(prog);

    this.prog = prog;
    this.locPos = gl.getAttribLocation(prog, "aPos");
    this.locNorm = gl.getAttribLocation(prog, "aNorm");
    this.locCol = gl.getAttribLocation(prog, "aCol");
    this.locVP = gl.getUniformLocation(prog, "uVP");
    this.locUnlit = gl.getUniformLocation(prog, "uUnlit");

    this.bufFloor = gl.createBuffer();
    this.bufHeatmap = gl.createBuffer();
    this.bufWalls = gl.createBuffer();
    this.bufDynamicLit = gl.createBuffer();
    this.bufDynamicGlow = gl.createBuffer();

    this.dynLitBuilder = new MeshBuilder();
    this.dynGlowBuilder = new MeshBuilder();
  }

  _compileShader(type, src) {
    const gl = this.gl;
    const sh = gl.createShader(type);
    gl.shaderSource(sh, src);
    gl.compileShader(sh);
    return sh;
  }

  _bindEvents() {
    const el = this.hudCanvas;
    el.addEventListener("contextmenu", (e) => e.preventDefault());

    el.addEventListener("mousedown", (e) => {
      this.dragging = true;
      this.dragMode = e.button === 2 || e.shiftKey ? "pan" : "orbit";
      this.lastMouse = [e.clientX, e.clientY];
      this.mouseDownPos = [e.clientX, e.clientY];
    });

    window.addEventListener("mousemove", (e) => {
      const rect = el.getBoundingClientRect();
      if (
        e.clientX >= rect.left &&
        e.clientX <= rect.right &&
        e.clientY >= rect.top &&
        e.clientY <= rect.bottom
      ) {
        this.hoverScreen = [e.clientX - rect.left, e.clientY - rect.top];
      } else {
        this.hoverScreen = null;
      }

      if (!this.dragging) return;
      const dx = e.clientX - this.lastMouse[0];
      const dy = e.clientY - this.lastMouse[1];
      this.lastMouse = [e.clientX, e.clientY];

      if (this.dragMode === "orbit") {
        this.cam.yaw -= dx * 0.0065;
        this.cam.pitch = Math.max(0.12, Math.min(1.48, this.cam.pitch + dy * 0.0065));
      } else {
        const panScale = this.cam.dist * 0.0014;
        const cosY = Math.cos(this.cam.yaw);
        const sinY = Math.sin(this.cam.yaw);
        this.cam.target[0] -= (cosY * dx - sinY * dy) * panScale;
        this.cam.target[2] -= (sinY * dx + cosY * dy) * panScale;
      }
    });

    window.addEventListener("mouseup", (e) => {
      if (!this.dragging) return;
      this.dragging = false;
      const moveDist = Math.hypot(e.clientX - this.mouseDownPos[0], e.clientY - this.mouseDownPos[1]);
      if (moveDist < 5 && e.button === 0) {
        const rect = el.getBoundingClientRect();
        const sx = e.clientX - rect.left;
        const sy = e.clientY - rect.top;
        this._handlePick(sx, sy);
      }
    });

    el.addEventListener(
      "wheel",
      (e) => {
        e.preventDefault();
        const factor = e.deltaY > 0 ? 1.1 : 0.91;
        this.cam.dist = Math.max(14, Math.min(640, this.cam.dist * factor));
      },
      { passive: false }
    );
  }

  _handlePick(sx, sy) {
    let bestId = null;
    let bestDist = 26;
    for (const pn of this.projectedNodes) {
      const d = Math.hypot(pn.sx - sx, pn.sy - sy);
      if (d < bestDist) {
        bestDist = d;
        bestId = pn.id;
      }
    }
    if (bestId !== null && this.onSelectNode) {
      this.onSelectNode(bestId);
    }
  }

  toWorld(x, y, alt = 0) {
    const w = this.scenario ? this.scenario.width : 100;
    const h = this.scenario ? this.scenario.height : 100;
    return [x - w * 0.5, alt, y - h * 0.5];
  }

  getTierPositions() {
    if (!this.scenario) return { fog: [0, 14, 0], cloud: [20, 26, -15], scale: 1 };
    const span = Math.max(this.scenario.width, this.scenario.height);
    const s = Math.max(0.55, Math.min(1.65, span / 95.0));
    const root = this.scenario.nodes[0];
    const rw = this.toWorld(root.x, root.y, 0);
    const fogAlt = 10.5 * s;
    const cloudAlt = 21.0 * s;
    return {
      rootGround: rw,
      fog: [rw[0], fogAlt, rw[2]],
      cloud: [this.scenario.width * 0.12, cloudAlt, -this.scenario.height * 0.22],
      scale: s,
    };
  }

  setCameraPreset(preset, selectedNode) {
    if (!this.scenario) return;
    const span = Math.max(this.scenario.width, this.scenario.height);
    const wide = this.scenario.width / Math.max(1, this.scenario.height) >= 2.2;
    const tiers = this.getTierPositions();

    if (preset === "iso") {
      this.cam.target = [0, (wide ? 4.5 : 3.0) * tiers.scale, 0];
      this.cam.yaw = wide ? -0.34 : -0.52;
      this.cam.pitch = wide ? 0.68 : 0.64;
      this.cam.dist = span * (wide ? 1.24 : 1.08);
    } else if (preset === "top") {
      this.cam.target = [0, 0, 0];
      this.cam.yaw = 0.0;
      this.cam.pitch = 1.46;
      this.cam.dist = span * (wide ? 1.18 : 1.05);
    } else if (preset === "fog") {
      this.cam.target = [tiers.fog[0] * 0.7, tiers.fog[1] * 0.85, tiers.fog[2] * 0.7];
      this.cam.yaw = -0.75;
      this.cam.pitch = 0.42;
      this.cam.dist = Math.max(24, span * 0.48);
    } else if (preset === "node" && selectedNode) {
      const nw = this.toWorld(selectedNode.x, selectedNode.y, 1.5 * tiers.scale);
      this.cam.target = [nw[0], nw[1], nw[2]];
      this.cam.yaw = -0.4;
      this.cam.pitch = 0.48;
      this.cam.dist = Math.max(16, span * 0.28);
    }
  }

  setScenario(scenario) {
    this.scenario = scenario;
    this.setCameraPreset("iso");
    this._rebuildStaticMeshes();
  }

  _rebuildStaticMeshes() {
    if (!this.gl || !this.scenario) return;
    const gl = this.gl;
    const sc = this.scenario;
    const W = sc.width;
    const H = sc.height;

    // 1. Floor slab, zones & engineering grid lines
    const floorB = new MeshBuilder();
    floorB.addBox(0, -0.45, 0, W + 4, 0.8, H + 4, [0.055, 0.082, 0.145, 1.0]);
    floorB.addBox(0, -0.04, 0, W, 0.06, H, [0.075, 0.11, 0.185, 1.0]);

    // Extra lightweight 3D architectural grounds for the 56,000 m^2 (350x160m) Expanded Site
    if (W >= 340) {
      // Outdoor perimeter green belt & asphalt roads/aprons
      floorB.addBox(0, -0.005, 0, W - 1.2, 0.015, H - 1.2, [0.07, 0.14, 0.12, 0.95]);
      // Perimeter loop road & southern Car Park / Loading Yard asphalt
      floorB.addBox(0, 0.004, 15.0 - H * 0.5, 316.0, 0.014, 13.0, [0.10, 0.13, 0.19, 0.95]);
      floorB.addBox(18.0 - W * 0.5, 0.004, -5.0, 14.0, 0.014, 118.0, [0.10, 0.13, 0.19, 0.95]);
      floorB.addBox(182.0 - W * 0.5, 0.004, 131.0 - H * 0.5, 312.0, 0.014, 48.0, [0.09, 0.12, 0.18, 0.95]);
      // Indoor Factory Building Concrete Floor Slab (250x80m + New Logistics Wing)
      floorB.addBox(156.7 - W * 0.5, 0.010, 65.1 - H * 0.5, 251.0, 0.018, 76.5, [0.12, 0.16, 0.25, 1.0]);
      floorB.addBox(304.1 - W * 0.5, 0.010, 67.3 - H * 0.5, 43.8, 0.018, 42.7, [0.12, 0.16, 0.25, 1.0]);
      // Dedicated Green-Trimmed EV Charging Plaza Pad in Car Park
      floorB.addBox(113.0 - W * 0.5, 0.024, 132.5 - H * 0.5, 42.0, 0.015, 17.5, [0.06, 0.28, 0.20, 0.85]);
      // 3 Docked Semi-Truck Loading Bays under New Logistics Wing
      for (const tx of [290.2, 299.0, 307.8]) {
        floorB.addBox(tx - W * 0.5, 0.38, 97.5 - H * 0.5, 3.2, 0.72, 11.5, [0.20, 0.26, 0.36, 0.72]);
      }
    }

    for (const z of sc.zones || []) {
      const rgb = hexToRgb01(z.color);
      const cx = z.x + z.w * 0.5 - W * 0.5;
      const cz = z.y + z.h * 0.5 - H * 0.5;
      floorB.addBox(cx, 0.015, cz, z.w, 0.02, z.h, [rgb[0], rgb[1], rgb[2], 0.55]);
    }

    const step = W >= 150 ? 10 : W <= 50 ? 5 : 10;
    for (let gx = 0; gx <= W; gx += step) {
      floorB.addBox(gx - W * 0.5, 0.035, 0, 0.07, 0.01, H, [0.22, 0.32, 0.48, 0.35]);
    }
    for (let gy = 0; gy <= H; gy += step) {
      floorB.addBox(0, 0.035, gy - H * 0.5, W, 0.01, 0.07, [0.22, 0.32, 0.48, 0.35]);
    }

    const floorArr = floorB.toFloat32Array();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.bufFloor);
    gl.bufferData(gl.ARRAY_BUFFER, floorArr, gl.STATIC_DRAW);
    this.staticOpaqueCount = floorArr.length / 10;

    // 2. 2.4 GHz Cooja MRM / UDGM RF Coverage Heatmap Mesh
    const heatB = new MeshBuilder();
    const nx = W >= 300 ? 96 : W >= 150 ? 64 : 44;
    const ny = H >= 120 ? 52 : H >= 80 ? 44 : 28;
    const dx = W / nx;
    const dy = H / ny;

    const rssiGrid = [];
    for (let iy = 0; iy <= ny; iy++) {
      const row = [];
      for (let ix = 0; ix <= nx; ix++) {
        const px = Math.min(W - 0.2, Math.max(0.2, ix * dx));
        const py = Math.min(H - 0.2, Math.max(0.2, iy * dy));
        row.push(rssiToColor(computeCoojaRssi(px, py, sc)));
      }
      rssiGrid.push(row);
    }

    for (let iy = 0; iy < ny; iy++) {
      for (let ix = 0; ix < nx; ix++) {
        const x0 = ix * dx - W * 0.5;
        const x1 = (ix + 1) * dx - W * 0.5;
        const z0 = iy * dy - H * 0.5;
        const z1 = (iy + 1) * dy - H * 0.5;
        const c = rssiGrid[iy][ix];
        heatB.pushQuad(
          [x0, 0.05, z0],
          [x0, 0.05, z1],
          [x1, 0.05, z1],
          [x1, 0.05, z0],
          [0, 1, 0],
          [c[0], c[1], c[2], 0.36]
        );
      }
    }
    const heatArr = heatB.toFloat32Array();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.bufHeatmap);
    gl.bufferData(gl.ARRAY_BUFFER, heatArr, gl.STATIC_DRAW);
    this.heatmapCount = heatArr.length / 10;

    // 3. 3D Factory Walls, Heavy Firewalls, Metal Cold-Walls & Solid Steel CNC Machinery
    this._rebuildWallsBuffer();
  }

  _rebuildWallsBuffer() {
    if (!this.gl || !this.scenario) return;
    const gl = this.gl;
    const sc = this.scenario;
    const W = sc.width;
    const H = sc.height;
    const wallB = new MeshBuilder();
    const alpha = this.wallXray ? 0.28 : 0.86;

    for (const ob of sc.obstacles || []) {
      const cx = ob.x + ob.w * 0.5 - W * 0.5;
      const cz = ob.y + ob.h * 0.5 - H * 0.5;
      const h3d = ob.z || 3.4;
      let col = [0.33, 0.41, 0.53, alpha];
      if (ob.kind === "Outer Perimeter") {
        col = [0.22, 0.29, 0.40, this.wallXray ? 0.18 : 0.52];
      } else if (ob.kind.includes("Firewall")) {
        col = [0.68, 0.18, 0.20, alpha];
      } else if (ob.kind.includes("Cold")) {
        col = [0.14, 0.48, 0.72, alpha];
      } else if (ob.kind.includes("Steel")) {
        col = [0.46, 0.53, 0.62, this.wallXray ? 0.42 : 0.96];
      } else if (ob.kind.includes("Welding")) {
        col = [0.65, 0.42, 0.16, alpha];
      }
      wallB.addBox(cx, h3d * 0.5, cz, ob.w, h3d, ob.h, col);
    }

    const wallArr = wallB.toFloat32Array();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.bufWalls);
    gl.bufferData(gl.ARRAY_BUFFER, wallArr, gl.STATIC_DRAW);
    this.staticWallCount = wallArr.length / 10;
  }

  setWallXray(xray) {
    this.wallXray = xray;
    this._rebuildWallsBuffer();
  }

  refreshEnvironment() {
    this._rebuildStaticMeshes();
  }

  _bindAndDraw(buffer, count, mode, unlit = false) {
    if (count <= 0) return;
    const gl = this.gl;
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    const stride = 10 * 4;
    gl.enableVertexAttribArray(this.locPos);
    gl.vertexAttribPointer(this.locPos, 3, gl.FLOAT, false, stride, 0);
    gl.enableVertexAttribArray(this.locNorm);
    gl.vertexAttribPointer(this.locNorm, 3, gl.FLOAT, false, stride, 3 * 4);
    gl.enableVertexAttribArray(this.locCol);
    gl.vertexAttribPointer(this.locCol, 4, gl.FLOAT, false, stride, 6 * 4);
    gl.uniform1f(this.locUnlit, unlit ? 1.0 : 0.0);
    gl.drawArrays(mode, 0, count);
  }

  render(state, nowSec) {
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const rect = this.glCanvas.parentElement.getBoundingClientRect();
    const cssW = Math.max(10, Math.floor(rect.width));
    const cssH = Math.max(10, Math.floor(rect.height));

    if (this.glCanvas.width !== Math.floor(cssW * dpr) || this.glCanvas.height !== Math.floor(cssH * dpr)) {
      this.glCanvas.width = Math.floor(cssW * dpr);
      this.glCanvas.height = Math.floor(cssH * dpr);
      this.hudCanvas.width = Math.floor(cssW * dpr);
      this.hudCanvas.height = Math.floor(cssH * dpr);
    }

    if (!this.gl || !this.scenario) return;
    const gl = this.gl;
    gl.viewport(0, 0, this.glCanvas.width, this.glCanvas.height);
    gl.clearColor(0.035, 0.055, 0.105, 1.0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);

    // Compute Camera VP matrix
    const ex = this.cam.target[0] + this.cam.dist * Math.cos(this.cam.pitch) * Math.sin(this.cam.yaw);
    const ey = this.cam.target[1] + this.cam.dist * Math.sin(this.cam.pitch);
    const ez = this.cam.target[2] + this.cam.dist * Math.cos(this.cam.pitch) * Math.cos(this.cam.yaw);

    const proj = mat4Perspective((45 * Math.PI) / 180, cssW / cssH, 0.5, 1600.0);
    const view = mat4LookAt([ex, ey, ez], this.cam.target, [0, 1, 0]);
    this.vpMatrix = mat4Multiply(proj, view);
    gl.uniformMatrix4fv(this.locVP, false, this.vpMatrix);

    // Build dynamic lit & glowing geometry for current frame
    const litB = this.dynLitBuilder;
    const glowB = this.dynGlowBuilder;
    litB.clear();
    glowB.clear();

    const tiers = this.getTierPositions();
    const s = tiers.scale;
    const nodeScale = Math.max(0.45, Math.min(1.5, s * 0.85));

    // Gateway TX range ring on floor
    const rw = tiers.rootGround;
    glowB.addFlatRing(rw[0], 0.08, rw[2], this.scenario.tx_range - 0.25 * nodeScale, this.scenario.tx_range, 56, [
      0.22, 0.74, 0.97, 0.32,
    ]);

    // 1. Sensor Motes & RPL Parent Links
    for (const node of state.nodes) {
      const nw = this.toWorld(node.x, node.y, 0);
      const st = state.nodeLive.get(node.id) || {};
      const isSelected = state.selectedNodeId === node.id;

      let baseCol = [0.10, 0.74, 0.61, 1.0]; // Indoor leaf emerald
      if (node.tier === "root") {
        baseCol = [0.94, 0.28, 0.28, 1.0];
      } else if (node.tier === "relay") {
        baseCol = [0.22, 0.58, 0.96, 1.0];
      } else if (node.tier === "ev" || node.domain === "outdoor_ev") {
        baseCol = [0.16, 0.86, 0.38, 1.0]; // EV Charger bright green
      } else if (node.domain === "outdoor_iot") {
        baseCol = [0.20, 0.76, 0.96, 1.0]; // Outdoor Open-Field IoT cyan
      }

      // Shift node glow when experiencing elevated temp/vib/VoI
      const voi = st.lastVoi || 0;
      const alertAge = nowSec - (st.lastPacketWallSec || -99);
      if (node.id !== 1 && alertAge < 2.6) {
        if (voi >= 0.7) {
          baseCol = [0.98, 0.24, 0.24, 1.0];
          const pulseR = (0.8 + ((nowSec * 3.2) % 1.0) * 3.2) * nodeScale;
          glowB.addFlatRing(nw[0], 0.14, nw[2], pulseR * 0.82, pulseR, 24, [0.98, 0.25, 0.25, 0.65]);
        } else if (voi >= 0.35) {
          baseCol = [0.96, 0.65, 0.14, 1.0];
        }
      }

      if (node.tier === "root") {
        litB.addCylinder(nw[0], 0, nw[2], 1.25 * nodeScale, 0.7 * nodeScale, 16, [0.18, 0.24, 0.34, 1]);
        litB.addCylinder(nw[0], 0.7 * nodeScale, nw[2], 0.65 * nodeScale, 2.5 * nodeScale, 14, baseCol);
        const rotR = (1.6 + 0.35 * Math.sin(nowSec * 3.0)) * nodeScale;
        glowB.addFlatRing(nw[0], 0.15, nw[2], rotR * 0.82, rotR, 24, [0.96, 0.36, 0.36, 0.6]);
      } else if (node.tier === "relay") {
        litB.addBox(nw[0], 0.55 * nodeScale, nw[2], 1.35 * nodeScale, 1.1 * nodeScale, 1.35 * nodeScale, baseCol);
        litB.addCylinder(nw[0], 1.1 * nodeScale, nw[2], 0.16 * nodeScale, 1.15 * nodeScale, 8, [0.82, 0.90, 1.0, 1]);
      } else if (node.tier === "ev" || node.domain === "outdoor_ev") {
        // 3D EV Charging Kiosk Pedestal in Car Park
        litB.addBox(nw[0], 0.95 * nodeScale, nw[2], 0.95 * nodeScale, 1.9 * nodeScale, 0.65 * nodeScale, [0.12, 0.20, 0.28, 1]);
        litB.addBox(nw[0], 1.15 * nodeScale, nw[2], 1.02 * nodeScale, 0.55 * nodeScale, 0.72 * nodeScale, baseCol);
        glowB.addFlatRing(nw[0], 0.10, nw[2], 0.85 * nodeScale, 1.15 * nodeScale, 16, [0.18, 0.92, 0.44, 0.48]);
      } else {
        litB.addCylinder(nw[0], 0, nw[2], 0.85 * nodeScale, 0.85 * nodeScale, 12, baseCol);
        litB.addCylinder(nw[0], 0.85 * nodeScale, nw[2], 0.13 * nodeScale, 0.75 * nodeScale, 8, [0.75, 0.95, 0.90, 1]);
      }

      if (isSelected) {
        const selR = (1.9 + 0.25 * Math.sin(nowSec * 5.0)) * nodeScale;
        glowB.addFlatRing(nw[0], 0.18, nw[2], selR * 0.8, selR, 28, [0.99, 0.84, 0.22, 0.92]);
        glowB.addBeam([nw[0], 0.5 * nodeScale, nw[2]], [nw[0], 6.0 * nodeScale, nw[2]], 0.12 * nodeScale, [
          0.99, 0.84, 0.22, 0.38,
        ]);
      }

      // Draw active RPL parent link
      const parentId = st.parent || node.parent;
      if (node.id !== 1 && parentId > 0) {
        const pNode = state.nodeMap.get(parentId);
        if (pNode) {
          const pw = this.toWorld(pNode.x, pNode.y, 0);
          const mid = [
            (nw[0] + pw[0]) * 0.5,
            (1.35 + 0.35 * Math.min(3, node.hops || 1)) * nodeScale,
            (nw[2] + pw[2]) * 0.5,
          ];
          const linkRecent = alertAge < 1.3;
          const linkCol =
            node.tier === "relay"
              ? [0.24, 0.66, 0.98, linkRecent ? 0.82 : 0.36]
              : [0.15, 0.84, 0.68, linkRecent ? 0.78 : 0.30];
          const thick = (linkRecent ? 0.16 : 0.085) * nodeScale;
          glowB.addBeam([nw[0], 0.9 * nodeScale, nw[2]], mid, thick, linkCol);
          glowB.addBeam(mid, [pw[0], 0.9 * nodeScale, pw[2]], thick, linkCol);
        }
      }
    }

    // 2. Elevated 3D Fog Edge Compute Node (Qwen2.5-0.5B + JEV) & 8 Cache Buffer Slots
    const fogPos = tiers.fog;
    // Gateway -> Fog vertical serial/CoAP conduit
    glowB.addBeam(
      [rw[0], 2.8 * nodeScale, rw[2]],
      [fogPos[0], fogPos[1] - 1.4 * nodeScale, fogPos[2]],
      0.22 * nodeScale,
      [0.22, 0.78, 0.98, 0.55]
    );

    const fogCoreCol = state.slmFlashUntil > nowSec ? [0.68, 0.36, 0.98, 1.0] : [0.14, 0.58, 0.88, 1.0];
    litB.addBox(fogPos[0], fogPos[1], fogPos[2], 3.1 * nodeScale, 2.0 * nodeScale, 3.1 * nodeScale, [0.10, 0.16, 0.26, 1.0]);
    litB.addBox(fogPos[0], fogPos[1] + 0.15 * nodeScale, fogPos[2], 3.25 * nodeScale, 0.55 * nodeScale, 3.25 * nodeScale, fogCoreCol);

    if (state.slmFlashUntil > nowSec) {
      const slmR = (3.3 + 0.5 * Math.sin(nowSec * 10.0)) * nodeScale;
      glowB.addFlatRing(fogPos[0], fogPos[1], fogPos[2], slmR * 0.85, slmR, 32, [0.76, 0.44, 1.0, 0.85]);
    }

    // Orbiting JEV Cache Buffer Crystals (1..K, expanded default K=16 up to 24)
    const cap = Math.max(4, Math.min(24, state.cacheLimit || 16));
    const filled = state.bufferedCount || 0;
    const ringR = (cap > 12 ? 4.35 : 3.6) * nodeScale;
    for (let i = 0; i < cap; i++) {
      const ang = nowSec * 0.65 + (i / cap) * Math.PI * 2;
      const cx = fogPos[0] + Math.cos(ang) * ringR;
      const cz = fogPos[2] + Math.sin(ang) * ringR;
      const isFilled = i < filled;
      const cCol = isFilled ? [0.22, 0.82, 0.98, 0.96] : [0.22, 0.28, 0.38, 0.45];
      litB.addOctahedron(cx, fogPos[1], cz, (isFilled ? 0.52 : 0.32) * nodeScale, cCol);
    }

    // 3. Elevated 3D Cloud Ingestion Backend (FastAPI) & Backhaul Conduit
    const cloudPos = tiers.cloud;
    glowB.addBeam(fogPos, cloudPos, 0.18 * nodeScale, [0.38, 0.52, 0.78, 0.28]);
    litB.addCylinder(cloudPos[0], cloudPos[1] - 1.2 * nodeScale, cloudPos[2], 2.6 * nodeScale, 2.4 * nodeScale, 20, [
      0.14, 0.20, 0.34, 1.0,
    ]);
    litB.addCylinder(cloudPos[0], cloudPos[1] + 0.2 * nodeScale, cloudPos[2], 2.75 * nodeScale, 0.5 * nodeScale, 20, [
      0.32, 0.72, 0.98, 1.0,
    ]);

    // 4. Active Flying 3D CoAP Telemetry Packets (Multi-hop WSN -> Fog -> Cloud)
    for (const anim of state.activePackets) {
      const col =
        anim.action === "DIRECT_FORWARD"
          ? [0.98, 0.26, 0.26, 0.98]
          : anim.action === "SUMMARIZE"
          ? [0.72, 0.38, 0.98, 0.98]
          : [0.22, 0.78, 0.98, 0.98];

      if (anim.phase === "wsn") {
        // Multi-hop interpolation across anim.hopPoints3D
        const pts = anim.hopPoints3D;
        if (pts && pts.length >= 2) {
          const totalSegs = pts.length - 1;
          const scaled = Math.min(0.9999, Math.max(0, anim.t)) * totalSegs;
          const segIdx = Math.floor(scaled);
          const localT = scaled - segIdx;
          const pA = pts[segIdx];
          const pB = pts[segIdx + 1];
          const arcY = Math.sin(localT * Math.PI) * 1.8 * nodeScale;
          const px = pA[0] + (pB[0] - pA[0]) * localT;
          const py = pA[1] + (pB[1] - pA[1]) * localT + arcY;
          const pz = pA[2] + (pB[2] - pA[2]) * localT;

          litB.addOctahedron(px, py, pz, 0.62 * nodeScale, col);
          glowB.addBeam(pA, [px, py, pz], 0.18 * nodeScale, [col[0], col[1], col[2], 0.65]);
        }
      } else if (anim.phase === "to_fog") {
        const pA = [rw[0], 2.2 * nodeScale, rw[2]];
        const pB = fogPos;
        const px = pA[0] + (pB[0] - pA[0]) * anim.t;
        const py = pA[1] + (pB[1] - pA[1]) * anim.t;
        const pz = pA[2] + (pB[2] - pA[2]) * anim.t;
        litB.addOctahedron(px, py, pz, 0.70 * nodeScale, col);
        glowB.addBeam(pA, [px, py, pz], 0.28 * nodeScale, [col[0], col[1], col[2], 0.75]);
      } else if (anim.phase === "to_cloud") {
        const pA = fogPos;
        const pB = cloudPos;
        const px = pA[0] + (pB[0] - pA[0]) * anim.t;
        const py = pA[1] + (pB[1] - pA[1]) * anim.t;
        const pz = pA[2] + (pB[2] - pA[2]) * anim.t;
        const orbSize = (anim.action === "DIRECT_FORWARD" ? 0.95 : 0.88) * nodeScale;
        litB.addOctahedron(px, py, pz, orbSize, col);
        glowB.addBeam(pA, pB, (anim.action === "DIRECT_FORWARD" ? 0.42 : 0.34) * nodeScale, [
          col[0],
          col[1],
          col[2],
          0.62 * (1.0 - 0.5 * anim.t),
        ]);
      } else if (anim.phase === "cached_absorb") {
        const r = (1.2 + anim.t * 2.6) * nodeScale;
        glowB.addFlatRing(fogPos[0], fogPos[1], fogPos[2], r * 0.82, r, 24, [0.22, 0.82, 0.98, 0.75 * (1 - anim.t)]);
      }
    }

    // Upload dynamic buffers
    const litArr = litB.toFloat32Array();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.bufDynamicLit);
    gl.bufferData(gl.ARRAY_BUFFER, litArr, gl.DYNAMIC_DRAW);

    const glowArr = glowB.toFloat32Array();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.bufDynamicGlow);
    gl.bufferData(gl.ARRAY_BUFFER, glowArr, gl.DYNAMIC_DRAW);

    // Draw Pass 1: Opaque Lit Geometry (Floor + Motes + Fog/Cloud structures)
    gl.disable(gl.BLEND);
    gl.depthMask(true);
    this._bindAndDraw(this.bufFloor, this.staticOpaqueCount, gl.TRIANGLES, false);
    this._bindAndDraw(this.bufDynamicLit, litArr.length / 10, gl.TRIANGLES, false);

    // Draw Pass 2: Alpha-Blended Heatmap, Walls & Volumetric Beams
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);

    if (this.showHeatmap) {
      gl.depthMask(false);
      this._bindAndDraw(this.bufHeatmap, this.heatmapCount, gl.TRIANGLES, true);
    }

    gl.depthMask(!this.wallXray);
    this._bindAndDraw(this.bufWalls, this.staticWallCount, gl.TRIANGLES, false);

    gl.depthMask(false);
    this._bindAndDraw(this.bufDynamicGlow, glowArr.length / 10, gl.TRIANGLES, true);
    gl.depthMask(true);

    // Draw Crisp 2D Projected HUD Labels & Overlay
    this._renderHud(state, cssW, cssH, dpr, tiers, nodeScale);
  }

  _renderHud(state, cssW, cssH, dpr, tiers, nodeScale) {
    const ctx = this.hudCtx;
    ctx.save();
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, cssW, cssH);

    this.projectedNodes = [];

    // Room Zone subtle 3D labels
    if (this.showLabels && this.scenario.zones) {
      ctx.font = "600 10px 'Inter', system-ui, sans-serif";
      ctx.textAlign = "center";
      for (const z of this.scenario.zones) {
        const zw = this.toWorld(z.x + z.w * 0.5, z.y + z.h * 0.5, 0.15);
        const sp = projectToScreen(this.vpMatrix, zw[0], zw[1], zw[2], cssW, cssH);
        if (sp && sp.depth < 460) {
          ctx.fillStyle = "rgba(186, 208, 238, 0.45)";
          ctx.fillText(z.label, sp.x, sp.y);
        }
      }
    }

    // Project Sensor Nodes with Compact, Non-Massive Status + Type + Sent Data + Freshness HUD
    const rawProj = [];
    for (const node of state.nodes) {
      const nw = this.toWorld(node.x, node.y, (node.tier === "root" ? 3.4 : 1.9) * nodeScale);
      const sp = projectToScreen(this.vpMatrix, nw[0], nw[1], nw[2], cssW, cssH);
      if (!sp) continue;
      this.projectedNodes.push({ id: node.id, sx: sp.x, sy: sp.y + 8, node });
      rawProj.push({ node, sp });
    }

    if (this.showLabels && this.labelMode !== "off") {
      const nowWallSec = performance.now() * 0.001;
      // Prioritize selected, critical/warning, recently active, and closer nodes for full 2-line compact chip
      const enriched = rawProj.map(({ node, sp }) => {
        const st = state.nodeLive.get(node.id) || {};
        const isSel = state.selectedNodeId === node.id;
        const hasTx = st.lastTemp !== undefined;
        const ageSec = hasTx
          ? state.sourceMode === "replay" && st.lastSimSec !== undefined
            ? Math.max(0, state.simClockSec - st.lastSimSec)
            : Math.max(0, nowWallSec - (st.lastPacketWallSec || nowWallSec))
          : null;
        const voi = st.lastVoi || 0;
        let status = node.id === 1 ? "ROOT" : node.unreachable ? "OFF" : !hasTx ? "WAIT" : voi >= 0.70 ? "CRIT" : voi >= 0.38 ? "WARN" : "OK";
        const prio =
          (isSel ? 1000 : 0) +
          (node.id === 1 ? 800 : 0) +
          (status === "CRIT" ? 500 : status === "WARN" ? 300 : 0) +
          (ageSec !== null && ageSec < 3.0 ? 180 : 0) -
          sp.depth * 0.35;
        return { node, sp, st, isSel, hasTx, ageSec, status, prio };
      });

      enriched.sort((a, b) => b.prio - a.prio);
      const occupied = []; // Placed screen boxes to prevent massive overlapping clutter

      for (const item of enriched) {
        const { node, sp, st, isSel, hasTx, ageSec, status } = item;
        const typeShort = node.type_short || (node.tier === "root" ? "FOG-GW" : node.tier === "relay" ? "RELAY" : "IOT");
        const ageTxt =
          node.id === 1
            ? "LIVE"
            : ageSec === null
            ? "—"
            : ageSec < 0.9
            ? "new"
            : ageSec < 60
            ? `${ageSec.toFixed(0)}s`
            : `${Math.floor(ageSec)}s`;

        const dotCol =
          status === "CRIT"
            ? "#ef4444"
            : status === "WARN"
            ? "#f59e0b"
            : status === "OK"
            ? "#10b981"
            : status === "ROOT"
            ? "#f87171"
            : "#64748b";

        // Check if full 2-line micro-chip (~76x21px) fits without colliding with a higher-priority chip
        const wantTwoLine = this.labelMode === "compact" && (isSel || node.id === 1 || sp.depth < 360);
        const fullW = isSel ? 88 : 76;
        const fullH = 21;
        const candX = sp.x - fullW * 0.5;
        const candY = sp.y - fullH - 2;

        let collides = false;
        if (!isSel && node.id !== 1) {
          for (const b of occupied) {
            if (
              candX < b.x + b.w + 2 &&
              candX + fullW + 2 > b.x &&
              candY < b.y + b.h + 2 &&
              candY + fullH + 2 > b.y
            ) {
              collides = true;
              break;
            }
          }
        }

        if (wantTwoLine && !collides) {
          // Compact 2-line micro-chip: [● N#·TYPE   Δt] + [25.4°C·0.28g] + 1.5px freshness bar
          occupied.push({ x: candX, y: candY, w: fullW, h: fullH });

          ctx.fillStyle = isSel ? "rgba(250, 204, 21, 0.94)" : "rgba(11, 18, 34, 0.80)";
          ctx.strokeStyle = isSel
            ? "#fef08a"
            : status === "CRIT"
            ? "rgba(239, 68, 68, 0.85)"
            : status === "WARN"
            ? "rgba(245, 158, 11, 0.8)"
            : node.domain === "outdoor_ev"
            ? "rgba(34, 197, 94, 0.65)"
            : node.tier === "relay"
            ? "rgba(56, 189, 248, 0.6)"
            : "rgba(45, 212, 191, 0.45)";
          ctx.lineWidth = isSel ? 1.3 : 0.9;
          ctx.beginPath();
          ctx.roundRect(candX, candY, fullW, fullH, 4);
          ctx.fill();
          ctx.stroke();

          // Status dot
          ctx.fillStyle = isSel ? "#0f172a" : dotCol;
          ctx.beginPath();
          ctx.arc(candX + 5.5, candY + 6.5, 2.3, 0, Math.PI * 2);
          ctx.fill();

          // Line 1: N#·TYPE (left) & freshness age (right)
          ctx.font = "700 8.5px 'JetBrains Mono', monospace";
          ctx.fillStyle = isSel ? "#0f172a" : "#f8fafc";
          ctx.textAlign = "left";
          ctx.fillText(`N${node.id}·${typeShort}`, candX + 10, candY + 9.2);

          ctx.font = "600 7.8px 'JetBrains Mono', monospace";
          ctx.fillStyle = isSel
            ? "#1e293b"
            : ageSec !== null && ageSec <= 4.0
            ? "#34d399"
            : "#94a3b8";
          ctx.textAlign = "right";
          ctx.fillText(ageTxt, candX + fullW - 3.5, candY + 9.2);

          // Line 2: What it sent (or status if waiting)
          const sentLine =
            node.id === 1
              ? `GW·${status}`
              : hasTx
              ? `${st.lastTemp.toFixed(1)}° ${st.lastVib.toFixed(2)}g`
              : `${status}·idle`;
          ctx.font = "500 8px 'JetBrains Mono', monospace";
          ctx.fillStyle = isSel
            ? "#0f172a"
            : status === "CRIT"
            ? "#fca5a5"
            : status === "WARN"
            ? "#fde68a"
            : hasTx
            ? "#bae6fd"
            : "#64748b";
          ctx.textAlign = "left";
          ctx.fillText(sentLine, candX + 4.5, candY + 18.0);

          // Ultra-thin bottom freshness decay bar (1.5px)
          if (ageSec !== null && !isSel) {
            const freshFrac = Math.max(0.08, 1.0 - Math.min(1.0, ageSec / 16.0));
            ctx.fillStyle = ageSec <= 4.0 ? "#10b981" : "#38bdf8";
            ctx.fillRect(candX + 2, candY + fullH - 1.8, (fullW - 4) * freshFrac, 1.4);
          }
        } else {
          // Ultra-compact 1-line mini-pill (~46x12px) when zoomed out / crowded so screen is never massive!
          const miniTxt = `N${node.id}·${typeShort.slice(0, 4)}`;
          const mw = 48;
          const mh = 12;
          const mx = sp.x - mw * 0.5;
          const my = sp.y - 12;

          let miniHit = false;
          for (const b of occupied) {
            if (mx < b.x + b.w && mx + mw > b.x && my < b.y + b.h && my + mh > b.y) {
              miniHit = true;
              break;
            }
          }
          if (!miniHit) {
            occupied.push({ x: mx, y: my, w: mw, h: mh });
            ctx.fillStyle = "rgba(11, 18, 34, 0.72)";
            ctx.strokeStyle = "rgba(100, 116, 139, 0.38)";
            ctx.lineWidth = 0.7;
            ctx.beginPath();
            ctx.roundRect(mx, my, mw, mh, 3);
            ctx.fill();
            ctx.stroke();

            ctx.fillStyle = dotCol;
            ctx.beginPath();
            ctx.arc(mx + 4.2, my + 6, 1.9, 0, Math.PI * 2);
            ctx.fill();

            ctx.font = "600 7.6px 'JetBrains Mono', monospace";
            ctx.fillStyle = "#e2e8f0";
            ctx.textAlign = "left";
            ctx.fillText(miniTxt, mx + 7.8, my + 8.8);
          }
        }
      }
    }

    // Project Elevated Fog Node Badge
    const fogSp = projectToScreen(
      this.vpMatrix,
      tiers.fog[0],
      tiers.fog[1] + 2.2 * nodeScale,
      tiers.fog[2],
      cssW,
      cssH
    );
    if (fogSp) {
      this._drawTierPill(
        ctx,
        fogSp.x,
        fogSp.y,
        `🧠 FOG AGENT (Qwen2.5-0.5B + JEV) • Buffer ${state.bufferedCount}/${state.cacheLimit}`,
        "#0f172a",
        "#38bdf8"
      );
    }

    // Project Elevated Cloud Backend Badge
    const cloudSp = projectToScreen(
      this.vpMatrix,
      tiers.cloud[0],
      tiers.cloud[1] + 2.0 * nodeScale,
      tiers.cloud[2],
      cssW,
      cssH
    );
    if (cloudSp) {
      const savings = state.savingsPct.toFixed(1);
      this._drawTierPill(
        ctx,
        cloudSp.x,
        cloudSp.y,
        `☁ CLOUD FASTAPI • -${savings}% Backhaul`,
        "#0f172a",
        "#a855f7"
      );
    }

    // Hover node tooltip
    if (this.hoverScreen) {
      const [hx, hy] = this.hoverScreen;
      let hovered = null;
      let minD = 22;
      for (const pn of this.projectedNodes) {
        const d = Math.hypot(pn.sx - hx, pn.sy - hy);
        if (d < minD) {
          minD = d;
          hovered = pn.node;
        }
      }
      if (hovered) {
        const st = state.nodeLive.get(hovered.id) || {};
        const hasTx = st.lastTemp !== undefined;
        const nowWallSec = performance.now() * 0.001;
        const ageSec = hasTx
          ? state.sourceMode === "replay" && st.lastSimSec !== undefined
            ? Math.max(0, state.simClockSec - st.lastSimSec)
            : Math.max(0, nowWallSec - (st.lastPacketWallSec || nowWallSec))
          : null;
        const statusStr =
          hovered.id === 1
            ? "ACTIVE GATEWAY"
            : hovered.unreachable
            ? "OFFLINE"
            : !hasTx
            ? "WAITING FOR TX"
            : (st.lastVoi || 0) >= 0.7
            ? "CRITICAL ALERT"
            : (st.lastVoi || 0) >= 0.38
            ? "WARNING DRIFT"
            : "ONLINE (NOMINAL)";
        const freshStr =
          ageSec === null ? "No packet yet" : ageSec < 0.8 ? "Just transmitted (<1s ago)" : `${ageSec.toFixed(1)}s ago (Seq #${st.seq})`;
        const lines = [
          `N${hovered.id}: ${hovered.role} [${statusStr}]`,
          `Sensor Type: ${hovered.sensor_type || hovered.tier.toUpperCase()} • Zone: ${hovered.zone}`,
          hovered.id === 1
            ? `Indoor Fog DODAG Root • Duty TX: ${hovered.tx_duty_pct}%`
            : `Route: Parent N${st.parent || hovered.parent} (${st.hops || hovered.hops} hops) • RSSI: ${st.rssi ?? hovered.rssi} dBm • ETX: ${hovered.etx}`,
          hasTx
            ? `Sent: ${st.lastTemp.toFixed(1)}°C, ${st.lastVib.toFixed(2)}g, Bat ${st.bat ?? 100}% • VoI ν=${(st.lastVoi || 0).toFixed(2)} [${st.lastAction || "—"}]`
            : "Sent: — (waiting for next CoAP cycle)",
          `Transmission Age: ${freshStr}`,
        ];
        this._drawTooltip(ctx, hx + 14, hy + 12, lines, cssW, cssH);
      }
    }

    ctx.restore();
  }

  _drawTierPill(ctx, x, y, text, bg, border) {
    ctx.font = "700 11px 'Inter', system-ui, sans-serif";
    const w = ctx.measureText(text).width + 18;
    const maxW = ctx.canvas.width / Math.min(2, window.devicePixelRatio || 1);
    const bx = Math.max(8, Math.min(maxW - w - 8, x - w * 0.5));
    const by = y - 12;
    ctx.fillStyle = "rgba(11, 17, 32, 0.9)";
    ctx.strokeStyle = border;
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    ctx.roundRect(bx, by, w, 22, 11);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = "#f1f5f9";
    ctx.textAlign = "center";
    ctx.fillText(text, bx + w * 0.5, by + 14.5);
  }

  _drawTooltip(ctx, x, y, lines, maxW, maxH) {
    ctx.font = "500 11px 'JetBrains Mono', monospace";
    let w = 0;
    for (const l of lines) w = Math.max(w, ctx.measureText(l).width);
    const boxW = w + 20;
    const boxH = lines.length * 16 + 14;
    const bx = Math.min(maxW - boxW - 8, Math.max(8, x));
    const by = Math.min(maxH - boxH - 8, Math.max(8, y));

    ctx.fillStyle = "rgba(9, 14, 28, 0.94)";
    ctx.strokeStyle = "rgba(56, 189, 248, 0.65)";
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.roundRect(bx, by, boxW, boxH, 6);
    ctx.fill();
    ctx.stroke();

    ctx.textAlign = "left";
    lines.forEach((line, idx) => {
      ctx.fillStyle = idx === 0 ? "#38bdf8" : "#e2e8f0";
      ctx.fillText(line, bx + 10, by + 17 + idx * 16);
    });
  }
}
