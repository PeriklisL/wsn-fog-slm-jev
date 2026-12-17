/**
 * High-DPI Real-Time Telemetry, JEV Utility, Backhaul Traffic, and Multi-Seed Benchmark Charts
 */

function setupHiDPICanvas(canvas) {
  const rect = canvas.getBoundingClientRect();
  const w = Math.max(20, Math.floor(rect.width));
  const h = Math.max(20, Math.floor(rect.height));
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  if (canvas.width !== Math.floor(w * dpr) || canvas.height !== Math.floor(h * dpr)) {
    canvas.width = Math.floor(w * dpr);
    canvas.height = Math.floor(h * dpr);
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, w, h };
}

export function drawVoiStreamChart(canvas, history, noveltyThreshold = 0.25) {
  const { ctx, w, h } = setupHiDPICanvas(canvas);
  ctx.clearRect(0, 0, w, h);

  const padL = 34, padR = 10, padT = 14, padB = 20;
  const pw = Math.max(10, w - padL - padR);
  const ph = Math.max(10, h - padT - padB);

  // Background & horizontal grid
  ctx.fillStyle = "#091020";
  ctx.fillRect(0, 0, w, h);

  ctx.font = "500 9.5px 'JetBrains Mono', monospace";
  ctx.textAlign = "right";
  for (const val of [0.0, 0.5, 1.0]) {
    const y = padT + ph * (1 - val);
    ctx.strokeStyle = "rgba(148, 163, 184, 0.14)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(padL, y);
    ctx.lineTo(padL + pw, y);
    ctx.stroke();
    ctx.fillStyle = "#64748b";
    ctx.fillText(val.toFixed(1), padL - 5, y + 3);
  }

  // Novelty / VoI threshold dashed guide
  const gateVoI = 1.0 / (1.0 + Math.exp(-6.0 * (noveltyThreshold - 0.45)));
  const yGate = padT + ph * (1 - Math.max(0.15, Math.min(0.85, gateVoI)));
  ctx.save();
  ctx.strokeStyle = "rgba(250, 204, 21, 0.45)";
  ctx.setLineDash([4, 4]);
  ctx.beginPath();
  ctx.moveTo(padL, yGate);
  ctx.lineTo(padL + pw, yGate);
  ctx.stroke();
  ctx.restore();
  ctx.fillStyle = "rgba(250, 204, 21, 0.75)";
  ctx.textAlign = "left";
  ctx.fillText(`Gate τ=${noveltyThreshold.toFixed(2)}`, padL + 4, yGate - 4);

  const slice = history.slice(-65);
  if (!slice.length) {
    ctx.fillStyle = "#64748b";
    ctx.textAlign = "center";
    ctx.fillText("Αναμονή πακέτων CoAP...", padL + pw * 0.5, padT + ph * 0.5);
    return;
  }

  // Line waveform
  ctx.strokeStyle = "rgba(56, 189, 248, 0.65)";
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  slice.forEach((pt, i) => {
    const x = padL + (slice.length === 1 ? pw * 0.5 : (i / (slice.length - 1)) * pw);
    const y = padT + ph * (1 - Math.max(0, Math.min(1, pt.nu_k)));
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();

  // Decision markers + SLM invocation rings
  slice.forEach((pt, i) => {
    const x = padL + (slice.length === 1 ? pw * 0.5 : (i / (slice.length - 1)) * pw);
    const y = padT + ph * (1 - Math.max(0, Math.min(1, pt.nu_k)));
    const col =
      pt.action === "DIRECT_FORWARD"
        ? "#ef4444"
        : pt.action === "SUMMARIZE"
        ? "#a855f7"
        : "#38bdf8";

    if (pt.used_slm_eval) {
      ctx.strokeStyle = "#facc15";
      ctx.lineWidth = 1.3;
      ctx.beginPath();
      ctx.arc(x, y, 5.2, 0, Math.PI * 2);
      ctx.stroke();
    }

    ctx.fillStyle = col;
    ctx.beginPath();
    ctx.arc(x, y, pt.action === "DIRECT_FORWARD" ? 3.5 : 2.7, 0, Math.PI * 2);
    ctx.fill();
  });

  // Bottom legend
  ctx.font = "600 9px 'Inter', system-ui, sans-serif";
  const items = [
    ["#38bdf8", "CACHE"],
    ["#a855f7", "SUMMARIZE"],
    ["#ef4444", "DIRECT"],
    ["#facc15", "○ SLM Call"],
  ];
  let lx = padL;
  for (const [c, lbl] of items) {
    ctx.fillStyle = c;
    ctx.fillText(`● ${lbl}`, lx, h - 5);
    lx += ctx.measureText(`● ${lbl}`).width + 10;
  }
}

export function drawJevUtilityChart(canvas, utilities, selectedAction) {
  const { ctx, w, h } = setupHiDPICanvas(canvas);
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#091020";
  ctx.fillRect(0, 0, w, h);

  const u = utilities || { CACHE: 0.45, SUMMARIZE: -0.25, DIRECT_FORWARD: -0.30 };
  const rows = [
    { key: "CACHE", label: "CACHE (Local)", col: "#38bdf8", val: u.CACHE ?? 0 },
    { key: "SUMMARIZE", label: "SUMMARIZE (Batch)", col: "#a855f7", val: u.SUMMARIZE ?? 0 },
    { key: "DIRECT_FORWARD", label: "DIRECT (Urgent)", col: "#ef4444", val: u.DIRECT_FORWARD ?? 0 },
  ];

  const minU = -0.6;
  const maxU = 1.0;
  const span = maxU - minU;
  const padL = 108, padR = 52, top = 10;
  const barW = Math.max(20, w - padL - padR);
  const zeroX = padL + ((0 - minU) / span) * barW;

  // Zero reference line
  ctx.strokeStyle = "rgba(148, 163, 184, 0.35)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(zeroX, 6);
  ctx.lineTo(zeroX, h - 6);
  ctx.stroke();

  const rowH = (h - top * 2) / 3;
  rows.forEach((r, idx) => {
    const cy = top + idx * rowH + rowH * 0.5;
    const isWin = selectedAction === r.key;

    ctx.font = isWin ? "700 10px 'Inter', sans-serif" : "500 9.5px 'Inter', sans-serif";
    ctx.fillStyle = isWin ? "#f8fafc" : "#94a3b8";
    ctx.textAlign = "right";
    ctx.fillText(r.label, padL - 8, cy + 3.5);

    const clamped = Math.max(minU, Math.min(maxU, r.val));
    const valX = padL + ((clamped - minU) / span) * barW;
    const bx = Math.min(zeroX, valX);
    const bw = Math.max(2, Math.abs(valX - zeroX));

    ctx.fillStyle = isWin ? r.col : r.col + "55";
    ctx.beginPath();
    ctx.roundRect(bx, cy - 6.5, bw, 13, 3);
    ctx.fill();

    if (isWin) {
      ctx.strokeStyle = "#f8fafc";
      ctx.lineWidth = 1;
      ctx.stroke();
    }

    ctx.font = "700 9.5px 'JetBrains Mono', monospace";
    ctx.fillStyle = isWin ? r.col : "#94a3b8";
    ctx.textAlign = "left";
    const sign = r.val >= 0 ? "+" : "";
    ctx.fillText(`${sign}${r.val.toFixed(3)}`, padL + barW + 6, cy + 3.5);
  });
}

export function drawBackhaulSavingsChart(canvas, history) {
  const { ctx, w, h } = setupHiDPICanvas(canvas);
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#091020";
  ctx.fillRect(0, 0, w, h);

  const padL = 42, padR = 12, padT = 14, padB = 20;
  const pw = Math.max(10, w - padL - padR);
  const ph = Math.max(10, h - padT - padB);

  const slice = history.slice(-140);
  if (!slice.length) {
    ctx.fillStyle = "#64748b";
    ctx.font = "500 10px 'Inter', sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("Σωρευτική κίνηση Backhaul (Bytes)", padL + pw * 0.5, padT + ph * 0.5);
    return;
  }

  const maxB = Math.max(500, slice[slice.length - 1].cumBase);
  ctx.font = "500 9px 'JetBrains Mono', monospace";
  ctx.textAlign = "right";
  for (const frac of [0, 0.5, 1]) {
    const y = padT + ph * (1 - frac);
    ctx.strokeStyle = "rgba(148, 163, 184, 0.12)";
    ctx.beginPath();
    ctx.moveTo(padL, y);
    ctx.lineTo(padL + pw, y);
    ctx.stroke();
    const kb = ((maxB * frac) / 1024).toFixed(1);
    ctx.fillStyle = "#64748b";
    ctx.fillText(`${kb}K`, padL - 5, y + 3);
  }

  // Baseline Send-All curve
  ctx.strokeStyle = "rgba(148, 163, 184, 0.65)";
  ctx.setLineDash([4, 3]);
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  slice.forEach((pt, i) => {
    const x = padL + (slice.length === 1 ? pw : (i / (slice.length - 1)) * pw);
    const y = padT + ph * (1 - pt.cumBase / maxB);
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();
  ctx.setLineDash([]);

  // JEV Active Policy filled curve
  ctx.beginPath();
  slice.forEach((pt, i) => {
    const x = padL + (slice.length === 1 ? pw : (i / (slice.length - 1)) * pw);
    const y = padT + ph * (1 - pt.cumJev / maxB);
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  const lastX = padL + pw;
  ctx.lineTo(lastX, padT + ph);
  ctx.lineTo(padL, padT + ph);
  ctx.closePath();
  ctx.fillStyle = "rgba(16, 185, 129, 0.18)";
  ctx.fill();

  ctx.strokeStyle = "#10b981";
  ctx.lineWidth = 2.0;
  ctx.beginPath();
  slice.forEach((pt, i) => {
    const x = padL + (slice.length === 1 ? pw : (i / (slice.length - 1)) * pw);
    const y = padT + ph * (1 - pt.cumJev / maxB);
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();

  ctx.font = "600 9px 'Inter', sans-serif";
  ctx.textAlign = "left";
  ctx.fillStyle = "#94a3b8";
  ctx.fillText("--- Send-All (Cloud)", padL + 4, h - 5);
  ctx.fillStyle = "#10b981";
  ctx.fillText("━━ Fog SLM + JEV", padL + 115, h - 5);
}

/**
 * Renders the 4-panel Experimental Results & 5-Seed Ablation + Factory MRM comparison charts
 */
export function renderExperimentalResultsCharts(canvases, studioData) {
  const ab = studioData.ablation;
  const f1000 = studioData.factory1000_summary;
  const f200 = studioData.factory200_summary;

  // Chart 1: 4-Policy Backhaul Traffic Reduction (%)
  if (canvases.backhaul) {
    _drawBarCompare(
      canvases.backhaul,
      "Εξοικονόμηση Κίνησης Backhaul (%)",
      [
        { label: "Send-All", val: 0.0, sub: "31.0 KB", col: "#64748b" },
        { label: "Always-SLM", val: 55.21, sub: "13.9 KB", col: "#f59e0b" },
        { label: "Heuristic+JEV", val: 58.48, sub: "12.7 KB", col: "#3b82f6" },
        { label: "Hybrid SLM+JEV", val: 56.13, sub: "13.4 KB ★", col: "#10b981" },
      ],
      70,
      "%"
    );
  }

  // Chart 2: Fog Compute Energy (J / 100 packets)
  if (canvases.energy) {
    _drawBarCompare(
      canvases.energy,
      "Ενέργεια Κόμβου Fog (J / 100 πακέτα)",
      [
        { label: "Send-All", val: 0.01, sub: "0.0 J", col: "#64748b" },
        { label: "Always-SLM", val: 2355.3, sub: "p50: 1450ms", col: "#ef4444" },
        { label: "Heuristic+JEV", val: 0.16, sub: "p50: 0.04ms", col: "#3b82f6" },
        { label: "Hybrid SLM+JEV", val: 677.7, sub: "-71.2% | 0.07ms", col: "#10b981" },
      ],
      2600,
      " J"
    );
  }

  // Chart 3: 5-Seed Hybrid SLM + JEV Consistency (Savings % & F1*100)
  if (canvases.seeds) {
    const items = ab.per_seed.map((s) => ({
      label: `Seed ${s.seed}`,
      val: Number(s.hybrid_slm.savings_pct.toFixed(1)),
      sub: `F1=${s.hybrid_slm.f1.toFixed(3)}`,
      col: "#38bdf8",
    }));
    _drawBarCompare(canvases.seeds, "Σταθερότητα 5 Seeds (Backhaul Savings % & F1)", items, 70, "%");
  }

  // Chart 4: Open Hall vs Walled Factory MRM Latency p50 (ms) (+30% Obstacle Loss & 80-Node Site)
  if (canvases.factory) {
    const f350 = studioData.factory350_summary;
    const fBars = [
      { label: "1000m² Open", val: f1000.open.latency_p50_ms, sub: `PDR ${(f1000.open.overall_pdr * 100).toFixed(0)}%`, col: "#38bdf8" },
      { label: "1000m² Walls", val: f1000.walled.latency_p50_ms, sub: `PDR ${(f1000.walled.overall_pdr * 100).toFixed(0)}%`, col: "#a855f7" },
      { label: "10k m² Open", val: f200.open.latency_p50_ms, sub: `PDR ${(f200.open.overall_pdr * 100).toFixed(0)}%`, col: "#2dd4bf" },
      { label: "10k m² Walls", val: f200.walled.latency_p50_ms, sub: `PDR ${(f200.walled.overall_pdr * 100).toFixed(0)}%`, col: "#f97316" },
    ];
    if (f350 && f350.open && f350.walled) {
      fBars.push(
        { label: "56k m² Open", val: f350.open.latency_p50_ms, sub: `80N | ${(f350.open.overall_pdr * 100).toFixed(0)}%`, col: "#22c55e" },
        { label: "56k m² Site★", val: f350.walled.latency_p50_ms, sub: `80N | ${(f350.walled.overall_pdr * 100).toFixed(0)}%`, col: "#ef4444" }
      );
    }
    const maxLat = Math.max(180, ...fBars.map((b) => b.val * 1.18));
    _drawBarCompare(
      canvases.factory,
      "Επίδραση Τοίχων MRM (+30% Loss): WSN p50 (ms)",
      fBars,
      maxLat,
      " ms"
    );
  }
}

function _drawBarCompare(canvas, title, bars, maxVal, unit) {
  const { ctx, w, h } = setupHiDPICanvas(canvas);
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#0b1325";
  ctx.fillRect(0, 0, w, h);

  ctx.fillStyle = "#e2e8f0";
  ctx.font = "700 11.5px 'Inter', system-ui, sans-serif";
  ctx.textAlign = "left";
  ctx.fillText(title, 14, 20);

  const padL = 44, padR = 14, padT = 36, padB = 38;
  const pw = Math.max(20, w - padL - padR);
  const ph = Math.max(20, h - padT - padB);

  ctx.font = "500 9px 'JetBrains Mono', monospace";
  ctx.textAlign = "right";
  for (const f of [0, 0.5, 1.0]) {
    const y = padT + ph * (1 - f);
    ctx.strokeStyle = "rgba(148, 163, 184, 0.14)";
    ctx.beginPath();
    ctx.moveTo(padL, y);
    ctx.lineTo(padL + pw, y);
    ctx.stroke();
    ctx.fillStyle = "#64748b";
    ctx.fillText(Math.round(maxVal * f).toString(), padL - 6, y + 3);
  }

  const slotW = pw / bars.length;
  const barW = Math.min(54, slotW * 0.58);

  bars.forEach((b, idx) => {
    const cx = padL + slotW * (idx + 0.5);
    const bh = Math.max(3, (Math.min(maxVal, b.val) / maxVal) * ph);
    const bx = cx - barW * 0.5;
    const by = padT + ph - bh;

    ctx.fillStyle = b.col;
    ctx.beginPath();
    ctx.roundRect(bx, by, barW, bh, [5, 5, 0, 0]);
    ctx.fill();

    ctx.fillStyle = "#f8fafc";
    ctx.font = "700 10px 'JetBrains Mono', monospace";
    ctx.textAlign = "center";
    ctx.fillText(`${b.val}${unit}`, cx, by - 6);

    ctx.fillStyle = "#cbd5e1";
    ctx.font = "600 9.5px 'Inter', sans-serif";
    ctx.fillText(b.label, cx, padT + ph + 14);

    ctx.fillStyle = "#94a3b8";
    ctx.font = "500 8.5px 'JetBrains Mono', monospace";
    ctx.fillText(b.sub, cx, padT + ph + 27);
  });
}
