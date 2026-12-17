/**
 * Synchronized 2D Architectural CAD / Cooja Floorplan & Fog-Cloud Pipeline Renderer
 */

import { computeCoojaRssi, computePairRssi, rssiToColor } from "./jev_engine.js";

export class StudioRenderer2D {
  constructor(canvas, onSelectNode, onMapAction = null) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.onSelectNode = onSelectNode;
    this.onMapAction = onMapAction;
    this.scenario = null;
    this.showHeatmap = true;
    this.heatmapOffscreen = null;
    this.bgImageObj = null;
    this.bgImageSrc = null;
    this.hoverProbe = null;
    this.activeTool = "select";
    this.transform = { ox: 0, oy: 0, scale: 1 };

    this._bindEvents();
  }

  _bindEvents() {
    this.canvas.addEventListener("mousemove", (e) => {
      if (!this.scenario) return;
      const rect = this.canvas.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;
      const mx = (sx - this.transform.ox) / this.transform.scale;
      const my = (sy - this.transform.oy) / this.transform.scale;
      if (mx >= 0 && mx <= this.scenario.width && my >= 0 && my <= this.scenario.height) {
        const root = this.scenario.nodes[0];
        const directN1 = computePairRssi(root.x, root.y, mx, my, this.scenario);
        const meshRssi = computeCoojaRssi(mx, my, { ...this.scenario, rfFieldMode: "mesh" });
        let envTag = "";
        const bb = this.scenario.building_bounds;
        if (bb) {
          const inMain = mx >= bb.x && mx <= bb.x + bb.w && my >= bb.y && my <= bb.y + bb.h;
          const inWing = mx >= bb.wing_x && mx <= bb.wing_x + bb.wing_w && my >= bb.wing_y && my <= bb.wing_y + bb.wing_h;
          envTag = inMain || inWing ? " [INDOOR WALLED]" : " [OPEN FIELD]";
        }
        this.hoverProbe = {
          sx,
          sy,
          mx,
          my,
          rssi: computeCoojaRssi(mx, my, this.scenario),
          directN1,
          meshRssi,
          envTag,
        };
      } else {
        this.hoverProbe = null;
      }
    });

    this.canvas.addEventListener("mouseleave", () => {
      this.hoverProbe = null;
    });

    this.canvas.addEventListener("click", (e) => {
      if (!this.scenario) return;
      const rect = this.canvas.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;
      const mx = (sx - this.transform.ox) / this.transform.scale;
      const my = (sy - this.transform.oy) / this.transform.scale;

      if (
        this.activeTool &&
        this.activeTool !== "select" &&
        this.onMapAction &&
        mx >= 0 &&
        mx <= this.scenario.width &&
        my >= 0 &&
        my <= this.scenario.height
      ) {
        this.onMapAction(mx, my, this.activeTool);
        return;
      }

      if (!this.onSelectNode) return;
      let best = null;
      let minD = 20;
      for (const n of this.scenario.nodes) {
        const nx = this.transform.ox + n.x * this.transform.scale;
        const ny = this.transform.oy + n.y * this.transform.scale;
        const d = Math.hypot(nx - sx, ny - sy);
        if (d < minD) {
          minD = d;
          best = n.id;
        }
      }
      if (best !== null) this.onSelectNode(best);
    });
  }

  refreshEnvironment() {
    this._bakeHeatmap();
  }

  setScenario(scenario) {
    this.scenario = scenario;
    if (scenario && scenario.bg_image) {
      if (this.bgImageSrc !== scenario.bg_image) {
        this.bgImageSrc = scenario.bg_image;
        const img = new Image();
        img.onload = () => {
          if (this.bgImageSrc === scenario.bg_image) {
            this.bgImageObj = img;
          }
        };
        img.src = scenario.bg_image;
      }
    } else {
      this.bgImageObj = null;
      this.bgImageSrc = null;
    }
    this._bakeHeatmap();
  }

  _bakeHeatmap() {
    if (!this.scenario) return;
    const sc = this.scenario;
    const gw = sc.width >= 150 ? 180 : 120;
    const gh = sc.height >= 80 ? 120 : 80;
    const off = document.createElement("canvas");
    off.width = gw;
    off.height = gh;
    const octx = off.getContext("2d");
    const img = octx.createImageData(gw, gh);

    for (let iy = 0; iy < gh; iy++) {
      const py = ((iy + 0.5) / gh) * sc.height;
      for (let ix = 0; ix < gw; ix++) {
        const px = ((ix + 0.5) / gw) * sc.width;
        const rssi = computeCoojaRssi(px, py, sc);
        const col = rssiToColor(rssi);
        const idx = (iy * gw + ix) * 4;
        img.data[idx] = Math.round(col[0] * 255);
        img.data[idx + 1] = Math.round(col[1] * 255);
        img.data[idx + 2] = Math.round(col[2] * 255);
        img.data[idx + 3] = 98;
      }
    }
    octx.putImageData(img, 0, 0);
    this.heatmapOffscreen = off;
  }

  render(state, nowSec) {
    const rect = this.canvas.parentElement.getBoundingClientRect();
    const cssW = Math.max(10, Math.floor(rect.width));
    const cssH = Math.max(10, Math.floor(rect.height));
    const dpr = Math.min(2, window.devicePixelRatio || 1);

    if (this.canvas.width !== Math.floor(cssW * dpr) || this.canvas.height !== Math.floor(cssH * dpr)) {
      this.canvas.width = Math.floor(cssW * dpr);
      this.canvas.height = Math.floor(cssH * dpr);
    }

    if (!this.scenario) return;
    const sc = this.scenario;
    const ctx = this.ctx;
    ctx.save();
    ctx.scale(dpr, dpr);

    ctx.fillStyle = "#080e1c";
    ctx.fillRect(0, 0, cssW, cssH);

    // Reserve top 54px for 2D WSN -> Fog -> Cloud pipeline banner
    const padX = 28;
    const topBanner = 56;
    const padBottom = 24;
    const availW = Math.max(40, cssW - padX * 2);
    const availH = Math.max(40, cssH - topBanner - padBottom);
    const scale = Math.min(availW / sc.width, availH / sc.height);
    const mapW = sc.width * scale;
    const mapH = sc.height * scale;
    const ox = (cssW - mapW) * 0.5;
    const oy = topBanner + (availH - mapH) * 0.5;
    this.transform = { ox, oy, scale };

    // Top 2D Pipeline Strip (Gateway -> Fog SLM/JEV -> Cloud FastAPI)
    this._drawPipelineStrip(ctx, cssW, state, nowSec);

    // Map Background
    ctx.fillStyle = "#0d1629";
    ctx.strokeStyle = "#1e293b";
    ctx.lineWidth = 1.5;
    ctx.fillRect(ox, oy, mapW, mapH);

    // Optional architectural CAD / site floorplan image underlay
    if (this.bgImageObj && this.bgImageObj.complete) {
      ctx.save();
      ctx.globalAlpha = 0.42;
      ctx.drawImage(this.bgImageObj, ox, oy, mapW, mapH);
      ctx.restore();
    }

    // Zone fills & labels
    for (const z of sc.zones || []) {
      const zx = ox + z.x * scale;
      const zy = oy + z.y * scale;
      const zw = z.w * scale;
      const zh = z.h * scale;
      ctx.fillStyle = z.color + "66";
      ctx.fillRect(zx, zy, zw, zh);
      ctx.fillStyle = "rgba(203, 213, 225, 0.35)";
      ctx.font = "700 9.5px 'Inter', system-ui, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(z.label, zx + zw * 0.5, zy + zh * 0.5 + 3);
    }

    // Optional 2.4 GHz RSSI Heatmap
    if (this.showHeatmap && this.heatmapOffscreen) {
      ctx.drawImage(this.heatmapOffscreen, ox, oy, mapW, mapH);
    }

    // Engineering Grid
    const step = sc.width >= 150 ? 10 : 5;
    ctx.strokeStyle = "rgba(148, 163, 184, 0.12)";
    ctx.lineWidth = 0.8;
    ctx.beginPath();
    for (let gx = step; gx < sc.width; gx += step) {
      ctx.moveTo(ox + gx * scale, oy);
      ctx.lineTo(ox + gx * scale, oy + mapH);
    }
    for (let gy = step; gy < sc.height; gy += step) {
      ctx.moveTo(ox, oy + gy * scale);
      ctx.lineTo(ox + mapW, oy + gy * scale);
    }
    ctx.stroke();

    // Obstacles / Walls
    for (const ob of sc.obstacles || []) {
      const rx = ox + ob.x * scale;
      const ry = oy + ob.y * scale;
      const rw = Math.max(1.5, ob.w * scale);
      const rh = Math.max(1.5, ob.h * scale);
      if (ob.kind.includes("Steel")) {
        ctx.fillStyle = "#475569";
        ctx.strokeStyle = "#94a3b8";
      } else if (ob.kind.includes("Firewall")) {
        ctx.fillStyle = "#991b1b";
        ctx.strokeStyle = "#f87171";
      } else if (ob.kind.includes("Cold")) {
        ctx.fillStyle = "#075985";
        ctx.strokeStyle = "#38bdf8";
      } else {
        ctx.fillStyle = "#1e293b";
        ctx.strokeStyle = "#64748b";
      }
      ctx.lineWidth = 0.9;
      ctx.fillRect(rx, ry, rw, rh);
      ctx.strokeRect(rx, ry, rw, rh);
    }

    // Root 1-Hop TX Range Circle
    const root = state.nodes[0];
    const rpx = ox + root.x * scale;
    const rpy = oy + root.y * scale;
    ctx.save();
    ctx.beginPath();
    ctx.rect(ox, oy, mapW, mapH);
    ctx.clip();
    ctx.strokeStyle = "rgba(56, 189, 248, 0.42)";
    ctx.setLineDash([5, 5]);
    ctx.lineWidth = 1.3;
    ctx.beginPath();
    ctx.arc(rpx, rpy, sc.tx_range * scale, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();

    // RPL Directed Parent Links
    for (const n of state.nodes) {
      if (n.id === 1) continue;
      const st = state.nodeLive.get(n.id) || {};
      const pid = st.parent || n.parent;
      const pNode = state.nodeMap.get(pid);
      if (!pNode) continue;

      const x0 = ox + n.x * scale;
      const y0 = oy + n.y * scale;
      const x1 = ox + pNode.x * scale;
      const y1 = oy + pNode.y * scale;

      const recent = nowSec - (st.lastPacketWallSec || -99) < 1.2;
      ctx.strokeStyle =
        n.tier === "relay"
          ? recent
            ? "rgba(56, 189, 248, 0.95)"
            : "rgba(56, 189, 248, 0.42)"
          : recent
          ? "rgba(45, 212, 191, 0.92)"
          : "rgba(45, 212, 191, 0.34)";
      ctx.lineWidth = recent ? 2.2 : 1.25;
      ctx.beginPath();
      ctx.moveTo(x0, y0);
      ctx.lineTo(x1, y1);
      ctx.stroke();

      // Arrowhead near parent
      const ang = Math.atan2(y1 - y0, x1 - x0);
      const ax = x0 + (x1 - x0) * 0.72;
      const ay = y0 + (y1 - y0) * 0.72;
      ctx.fillStyle = ctx.strokeStyle;
      ctx.beginPath();
      ctx.moveTo(ax + Math.cos(ang) * 5, ay + Math.sin(ang) * 5);
      ctx.lineTo(ax + Math.cos(ang + 2.5) * 4.5, ay + Math.sin(ang + 2.5) * 4.5);
      ctx.lineTo(ax + Math.cos(ang - 2.5) * 4.5, ay + Math.sin(ang - 2.5) * 4.5);
      ctx.closePath();
      ctx.fill();
    }

    // Animated 2D CoAP Packets along RPL hops
    for (const anim of state.activePackets) {
      if (anim.phase !== "wsn" || !anim.hopNodes2D || anim.hopNodes2D.length < 2) continue;
      const pts = anim.hopNodes2D;
      const totalSegs = pts.length - 1;
      const scaled = Math.min(0.9999, Math.max(0, anim.t)) * totalSegs;
      const idx = Math.floor(scaled);
      const lt = scaled - idx;
      const pA = pts[idx];
      const pB = pts[idx + 1];
      const px = ox + (pA.x + (pB.x - pA.x) * lt) * scale;
      const py = oy + (pA.y + (pB.y - pA.y) * lt) * scale;
      const col =
        anim.action === "DIRECT_FORWARD"
          ? "#ef4444"
          : anim.action === "SUMMARIZE"
          ? "#a855f7"
          : "#38bdf8";

      ctx.fillStyle = col;
      ctx.shadowColor = col;
      ctx.shadowBlur = 10;
      ctx.beginPath();
      ctx.arc(px, py, 5, 0, Math.PI * 2);
      ctx.fill();
      ctx.shadowBlur = 0;
    }

    // Sensor Motes
    for (const n of state.nodes) {
      const nx = ox + n.x * scale;
      const ny = oy + n.y * scale;
      const isSel = state.selectedNodeId === n.id;
      const st = state.nodeLive.get(n.id) || {};

      if (isSel) {
        ctx.strokeStyle = "#facc15";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(nx, ny, 12, 0, Math.PI * 2);
        ctx.stroke();
      }

      if (n.tier === "root") {
        ctx.fillStyle = "#ef4444";
        ctx.strokeStyle = "#fecaca";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(nx, ny, 8.5, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      } else if (n.tier === "relay") {
        ctx.fillStyle = "#3b82f6";
        ctx.strokeStyle = "#bae6fd";
        ctx.lineWidth = 1.5;
        ctx.fillRect(nx - 5.5, ny - 5.5, 11, 11);
        ctx.strokeRect(nx - 5.5, ny - 5.5, 11, 11);
      } else if (n.tier === "ev" || n.domain === "outdoor_ev") {
        const alert = nowSec - (st.lastPacketWallSec || -99) < 2.2 && (st.lastVoi || 0) >= 0.65;
        ctx.fillStyle = alert ? "#f97316" : "#22c55e";
        ctx.strokeStyle = "#bbf7d0";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(nx, ny - 7);
        ctx.lineTo(nx + 7, ny);
        ctx.lineTo(nx, ny + 7);
        ctx.lineTo(nx - 7, ny);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      } else {
        const alert = nowSec - (st.lastPacketWallSec || -99) < 2.2 && (st.lastVoi || 0) >= 0.65;
        ctx.fillStyle = alert ? "#f97316" : n.domain === "outdoor_iot" ? "#38bdf8" : "#14b8a6";
        ctx.strokeStyle = "#ccfbf1";
        ctx.lineWidth = 1.3;
        ctx.beginPath();
        ctx.arc(nx, ny, sc.nodes.length >= 60 ? 4.8 : 6, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      }

      ctx.font = "700 9.5px 'JetBrains Mono', monospace";
      ctx.fillStyle = "#f8fafc";
      ctx.textAlign = "center";
      ctx.fillText(`N${n.id}`, nx, ny - 10);
    }

    // Map border & scale ruler
    ctx.strokeStyle = "#334155";
    ctx.lineWidth = 1.5;
    ctx.strokeRect(ox, oy, mapW, mapH);
    ctx.fillStyle = "#94a3b8";
    ctx.font = "600 10px 'JetBrains Mono', monospace";
    ctx.textAlign = "left";
    ctx.fillText(`${sc.width}m × ${sc.height}m (${sc.radio_model} 2.4 GHz)`, ox + 6, oy + mapH + 15);

    // Hover RF RSSI Probe
    if (this.hoverProbe) {
      const p = this.hoverProbe;
      const txt = `Probe (${p.mx.toFixed(1)}m, ${p.my.toFixed(1)}m)${p.envTag || ""}: Mesh ${p.meshRssi.toFixed(1)} dBm | Direct N1 ${p.directN1.toFixed(1)} dBm`;
      ctx.font = "600 10.5px 'JetBrains Mono', monospace";
      const tw = ctx.measureText(txt).width + 14;
      const bx = Math.min(cssW - tw - 8, p.sx + 12);
      const by = Math.max(58, p.sy - 26);
      ctx.fillStyle = "rgba(15, 23, 42, 0.92)";
      ctx.strokeStyle = "#38bdf8";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.roundRect(bx, by, tw, 20, 4);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#e2e8f0";
      ctx.fillText(txt, bx + 7, by + 13.5);
    }

    ctx.restore();
  }

  _drawPipelineStrip(ctx, cssW, state, nowSec) {
    const y = 26;
    const xGw = Math.max(95, cssW * 0.16);
    const xFog = cssW * 0.50;
    const xCloud = Math.min(cssW - 95, cssW * 0.84);

    // Conduit lines
    ctx.strokeStyle = "rgba(56, 189, 248, 0.35)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(xGw + 60, y);
    ctx.lineTo(xFog - 86, y);
    ctx.stroke();

    ctx.strokeStyle = "rgba(168, 85, 247, 0.35)";
    ctx.beginPath();
    ctx.moveTo(xFog + 86, y);
    ctx.lineTo(xCloud - 68, y);
    ctx.stroke();

    // Animated backhaul orbs on 2D strip
    for (const anim of state.activePackets) {
      if (anim.phase === "to_fog") {
        const px = xGw + 60 + (xFog - 86 - (xGw + 60)) * anim.t;
        ctx.fillStyle = "#38bdf8";
        ctx.beginPath();
        ctx.arc(px, y, 4.5, 0, Math.PI * 2);
        ctx.fill();
      } else if (anim.phase === "to_cloud") {
        const px = xFog + 86 + (xCloud - 68 - (xFog + 86)) * anim.t;
        ctx.fillStyle = anim.action === "DIRECT_FORWARD" ? "#ef4444" : "#a855f7";
        ctx.beginPath();
        ctx.arc(px, y, 5.5, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    const drawNodeBox = (cx, label, border, sub) => {
      ctx.fillStyle = "#0f172a";
      ctx.strokeStyle = border;
      ctx.lineWidth = 1.3;
      ctx.beginPath();
      ctx.roundRect(cx - 74, y - 16, 148, 32, 7);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#f8fafc";
      ctx.font = "700 10px 'Inter', system-ui, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(label, cx, y - 2);
      ctx.fillStyle = "#94a3b8";
      ctx.font = "600 9px 'JetBrains Mono', monospace";
      ctx.fillText(sub, cx, y + 10.5);
    };

    drawNodeBox(xGw, "📡 GATEWAY N1", "#ef4444", "CoAP /telemetry");
    drawNodeBox(
      xFog,
      "🧠 FOG SLM + JEV",
      state.slmFlashUntil > nowSec ? "#a855f7" : "#38bdf8",
      `Cache: ${state.bufferedCount}/${state.cacheLimit} slots`
    );
    drawNodeBox(xCloud, "☁ CLOUD FASTAPI", "#a855f7", `-${state.savingsPct.toFixed(1)}% Backhaul`);
  }
}
