/**
 * Main Controller for WSN-Fog-SLM 3D Studio
 * Connects Cooja Multi-Hop WSN Topologies (1), Fog SLM + JEV Decision Engine (2),
 * and Live Charts / FastAPI Cloud Backend / 5-Seed Experimental Benchmarks (3).
 */

import { STUDIO_DATA } from "./data.js";
import {
  JEVSimulatorEngine,
  buildRplHopPath,
} from "./jev_engine.js";
import { StudioRenderer3D } from "./renderer3d.js";
import { StudioRenderer2D } from "./renderer2d.js";
import {
  drawVoiStreamChart,
  drawJevUtilityChart,
  drawBackhaulSavingsChart,
  renderExperimentalResultsCharts,
} from "./charts.js";

const SCENARIO_ORDER = [
  "factory350_walls",
  "factory350_open",
  "factory200_walls",
  "factory200_open",
  "factory1000_walls",
  "factory1000_open",
  "grid16",
];

// Application State
const appState = {
  scenarioId: "factory350_walls",
  seed: "101",
  viewMode: "3d", // 3d | split | 2d | results
  sourceMode: "replay", // replay | live
  playing: true,
  speed: 1.0,
  rfFieldMode: "mesh", // mesh (Open Field vs Indoor Walls) | direct (Direct from Indoor Fog N1)

  scenario: null,
  nodes: [],
  nodeMap: new Map(),
  nodeLive: new Map(),
  selectedNodeId: 44,
  rosterFilter: "all",

  trace: [],
  traceIdx: 0,
  simClockSec: 0,

  activePackets: [],
  chartHistory: [],
  lastDecision: null,
  bufferedCount: 0,
  cacheLimit: 16,
  savingsPct: 0.0,
  slmFlashUntil: 0,

  fastApiOnline: false,
  liveCursor: 0,
};

const engine = new JEVSimulatorEngine({
  policy: "hybrid_slm",
  w_v: 0.55,
  w_e: 0.20,
  w_t: 0.25,
  noveltyThreshold: 0.25,
  cacheLimit: 16,
});

// DOM Elements
const elScenario = document.getElementById("scenarioSelect");
const elSeed = document.getElementById("seedSelect");
const elSourceMode = document.getElementById("sourceModeSelect");
const elPolicy = document.getElementById("policySelect");
const elBtnPlay = document.getElementById("btnPlayPause");
const elBtnStep = document.getElementById("btnStep");
const elBtnReset = document.getElementById("btnReset");
const elTimeline = document.getElementById("timelineRange");
const elSimTime = document.getElementById("simTimeLabel");
const elSimProg = document.getElementById("simProgressLabel");
const elFastApiUrl = document.getElementById("fastApiUrlInput");
const elChkPushApi = document.getElementById("chkPushFastApi");
const elApiPill = document.getElementById("apiStatusPill");
const elApiText = document.getElementById("apiStatusText");

const chartUtility = document.getElementById("chartUtility");
const chartVoi = document.getElementById("chartVoi");
const chartBackhaul = document.getElementById("chartBackhaul");

const renderer3d = new StudioRenderer3D(
  document.getElementById("glCanvas"),
  document.getElementById("hud3dCanvas"),
  (nodeId) => selectNode(nodeId)
);

const renderer2d = new StudioRenderer2D(
  document.getElementById("map2dCanvas"),
  (nodeId) => selectNode(nodeId)
);

function initUI() {
  // Populate scenarios
  SCENARIO_ORDER.forEach((id) => {
    const sc = STUDIO_DATA.scenarios[id];
    if (!sc) return;
    const opt = document.createElement("option");
    opt.value = id;
    opt.textContent = sc.title;
    elScenario.appendChild(opt);
  });

  populateFactoryBenchTable();

  elScenario.addEventListener("change", () => {
    loadScenario(elScenario.value);
  });

  elSeed.addEventListener("change", () => {
    appState.seed = elSeed.value;
    resetSimulation();
  });

  elSourceMode.addEventListener("change", () => {
    appState.sourceMode = elSourceMode.value;
    document.getElementById("replayControls").classList.toggle("hidden", appState.sourceMode === "live");
    resetSimulation();
    if (appState.sourceMode === "live") {
      pingFastApi();
    } else {
      updateApiPill();
    }
  });

  elPolicy.addEventListener("change", () => {
    engine.policy = elPolicy.value;
    onJevParameterChanged();
  });

  // 2. Parametric JEV & Hybrid SLM Sliders (live re-evaluation + live FastAPI sync)
  const bindSlider = (id, labelId, prop, fmt = (v) => v.toFixed(2)) => {
    const rng = document.getElementById(id);
    const lbl = document.getElementById(labelId);
    if (!rng || !lbl) return;
    rng.addEventListener("input", () => {
      const val = Number(rng.value);
      engine[prop] = val;
      if (prop === "cacheLimit") {
        appState.cacheLimit = val;
      }
      lbl.textContent = fmt(val);
      onJevParameterChanged();
    });
  };

  bindSlider("rngTau", "valTau", "noveltyThreshold");
  bindSlider("rngWv", "valWv", "w_v");
  bindSlider("rngWe", "valWe", "w_e");
  bindSlider("rngWt", "valWt", "w_t");
  bindSlider("rngCacheK", "valCacheK", "cacheLimit", (v) => String(Math.round(v)));
  bindSlider("rngFogP", "valFogP", "fogPressure");

  const btnResetJev = document.getElementById("btnResetJevParams");
  if (btnResetJev) {
    btnResetJev.addEventListener("click", () => {
      elPolicy.value = "hybrid_slm";
      engine.policy = "hybrid_slm";
      const defaults = [
        ["rngTau", "valTau", "noveltyThreshold", 0.25, "0.25"],
        ["rngWv", "valWv", "w_v", 0.55, "0.55"],
        ["rngWe", "valWe", "w_e", 0.20, "0.20"],
        ["rngWt", "valWt", "w_t", 0.25, "0.25"],
        ["rngCacheK", "valCacheK", "cacheLimit", 16, "16"],
        ["rngFogP", "valFogP", "fogPressure", 0.18, "0.18"],
      ];
      for (const [rId, lId, prop, numVal, txt] of defaults) {
        engine[prop] = numVal;
        const rEl = document.getElementById(rId);
        const lEl = document.getElementById(lId);
        if (rEl) rEl.value = String(numVal);
        if (lEl) lEl.textContent = txt;
      }
      appState.cacheLimit = 16;
      onJevParameterChanged();
    });
  }

  // Playback buttons
  elBtnPlay.addEventListener("click", () => {
    appState.playing = !appState.playing;
    elBtnPlay.textContent = appState.playing ? "⏸ Παύση" : "▶ Αναπαραγωγή";
  });

  elBtnStep.addEventListener("click", () => {
    appState.playing = false;
    elBtnPlay.textContent = "▶ Αναπαραγωγή";
    stepNextPacket();
  });

  elBtnReset.addEventListener("click", () => {
    resetSimulation();
  });

  document.querySelectorAll("#speedBtns button").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#speedBtns button").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      appState.speed = Number(btn.dataset.speed);
    });
  });

  elTimeline.addEventListener("input", () => {
    const targetIdx = Math.floor((Number(elTimeline.value) / 100) * appState.trace.length);
    fastSeekToIndex(targetIdx);
  });

  // View Tabs
  document.querySelectorAll("#viewTabs .tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => setViewMode(btn.dataset.view));
  });

  document.getElementById("btnBackTo3D").addEventListener("click", () => setViewMode("3d"));

  // Stage Camera & Layer buttons
  document.querySelectorAll("[data-cam]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const selNode = appState.nodeMap.get(appState.selectedNodeId);
      renderer3d.setCameraPreset(btn.dataset.cam, selNode);
    });
  });

  const btnHeat = document.getElementById("btnToggleHeatmap");
  btnHeat.addEventListener("click", () => {
    renderer3d.showHeatmap = !renderer3d.showHeatmap;
    renderer2d.showHeatmap = renderer3d.showHeatmap;
    btnHeat.classList.toggle("active", renderer3d.showHeatmap);
  });

  const btnRfMode = document.getElementById("btnToggleRfMode");
  if (btnRfMode) {
    btnRfMode.addEventListener("click", () => {
      appState.rfFieldMode = appState.rfFieldMode === "mesh" ? "direct" : "mesh";
      btnRfMode.textContent = appState.rfFieldMode === "mesh" ? "📡 Πεδίο: Έξω vs Μέσα" : "📡 Πεδίο: Άμεσο N1";
      btnRfMode.classList.toggle("active", appState.rfFieldMode === "mesh");
      if (appState.scenario) {
        appState.scenario.rfFieldMode = appState.rfFieldMode;
        renderer3d.refreshEnvironment();
        renderer2d.refreshEnvironment();
      }
    });
  }

  const btnXray = document.getElementById("btnToggleXray");
  btnXray.addEventListener("click", () => {
    renderer3d.setWallXray(!renderer3d.wallXray);
    btnXray.classList.toggle("active", renderer3d.wallXray);
  });

  const btnLabels = document.getElementById("btnToggleLabels");
  btnLabels.addEventListener("click", () => {
    const nextMode =
      renderer3d.labelMode === "compact"
        ? "minimal"
        : renderer3d.labelMode === "minimal"
        ? "off"
        : "compact";
    renderer3d.labelMode = nextMode;
    renderer3d.showLabels = nextMode !== "off";
    btnLabels.textContent =
      nextMode === "compact"
        ? "🏷 3D Status: Compact"
        : nextMode === "minimal"
        ? "🏷 3D Status: Mini"
        : "🏷 3D Status: Off";
    btnLabels.classList.toggle("active", nextMode !== "off");
  });

  document.querySelectorAll("#rosterFilters .rf-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#rosterFilters .rf-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      appState.rosterFilter = btn.dataset.rf || "all";
      renderSensorRoster();
    });
  });

  // Fault Injection Buttons
  document.getElementById("btnInjectThermal").addEventListener("click", () => {
    injectCustomPacket({ temp: 92.4, vib: 2.35, gt_event: "CRITICAL" });
  });
  document.getElementById("btnInjectVib").addEventListener("click", () => {
    injectCustomPacket({ temp: 36.8, vib: 5.65, gt_event: "CRITICAL" });
  });
  document.getElementById("btnInjectWarn").addEventListener("click", () => {
    injectCustomPacket({ temp: 46.5, vib: 1.65, gt_event: "WARNING" });
  });
  document.getElementById("btnInjectNormal").addEventListener("click", () => {
    injectCustomPacket({ temp: 24.2, vib: 0.31, gt_event: "NORMAL" });
  });

  // FastAPI Ping
  document.getElementById("btnTestApi").addEventListener("click", () => pingFastApi());

  // Auto-detect if served directly from FastAPI (/studio/) or GitHub Pages
  if (window.location.port === "8000" && window.location.protocol.startsWith("http")) {
    elFastApiUrl.value = window.location.origin;
    pingFastApi();
  } else {
    updateApiPill();
  }
}

function populateFactoryBenchTable() {
  const tbody = document.getElementById("factoryBenchTableBody");
  const f1 = STUDIO_DATA.factory1000_summary;
  const f2 = STUDIO_DATA.factory200_summary;
  const f3 = STUDIO_DATA.factory350_summary;
  const rows = [
    ["1,000 m² Open Hall (40×25m)", "16", `${(f1.open.overall_pdr * 100).toFixed(1)}%`, `${f1.open.latency_p50_ms} ms`, `${f1.open.latency_p95_ms} ms`, "1 hop", "factory1000_open"],
    ["1,000 m² Walled Factory (+30% Loss)", "16", `${(f1.walled.overall_pdr * 100).toFixed(1)}%`, `${f1.walled.latency_p50_ms} ms`, `${f1.walled.latency_p95_ms} ms`, "1–3 hops", "factory1000_walls"],
    ["10,000 m² Open Hall (200×50m)", "28", `${(f2.open.overall_pdr * 100).toFixed(1)}%`, `${f2.open.latency_p50_ms} ms`, `${f2.open.latency_p95_ms} ms`, "1–2 hops", "factory200_open"],
    ["10,000 m² Walled Megafactory (+30% Loss)", "28", `${(f2.walled.overall_pdr * 100).toFixed(1)}%`, `${f2.walled.latency_p50_ms} ms`, `${f2.walled.latency_p95_ms} ms`, "1–7 hops", "factory200_walls"],
  ];
  if (f3 && f3.open && f3.walled) {
    rows.push(
      ["56,000 m² Open-Field Site (350×160m)", "80", `${(f3.open.overall_pdr * 100).toFixed(1)}%`, `${f3.open.latency_p50_ms} ms`, `${f3.open.latency_p95_ms} ms`, "1–2 hops", "factory350_open"],
      ["56,000 m² Factory + EV Car Park & IoT ★", "80", `${(f3.walled.overall_pdr * 100).toFixed(1)}%`, `${f3.walled.latency_p50_ms} ms`, `${f3.walled.latency_p95_ms} ms`, "1–5 hops", "factory350_walls"]
    );
  }

  tbody.innerHTML = "";
  rows.forEach((r) => {
    const tr = document.createElement("tr");
    if (r[6].includes("walls")) tr.className = "row-highlight";
    tr.innerHTML = `
      <td><strong>${r[0]}</strong></td>
      <td>${r[1]}</td>
      <td>${r[2]}</td>
      <td>${r[3]}</td>
      <td>${r[4]}</td>
      <td><code>${r[5]}</code></td>
      <td><button class="btn-mini" data-load-sc="${r[6]}">Άνοιγμα σε 3D</button></td>
    `;
    tbody.appendChild(tr);
  });

  tbody.querySelectorAll("[data-load-sc]").forEach((btn) => {
    btn.addEventListener("click", () => {
      elScenario.value = btn.dataset.loadSc;
      loadScenario(btn.dataset.loadSc);
      setViewMode("3d");
    });
  });
}

function setViewMode(mode) {
  appState.viewMode = mode;
  document.querySelectorAll("#viewTabs .tab-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === mode);
  });

  const grid = document.getElementById("viewportsGrid");
  const p3d = document.getElementById("pane3d");
  const p2d = document.getElementById("pane2d");
  const resView = document.getElementById("resultsView");
  const toolbar = document.getElementById("stageToolbar");
  const legend = document.getElementById("legendBar");

  if (mode === "results") {
    resView.classList.remove("hidden");
    toolbar.classList.add("hidden");
    legend.classList.add("hidden");
    requestAnimationFrame(() => {
      renderExperimentalResultsCharts(
        {
          backhaul: document.getElementById("resChartBackhaul"),
          energy: document.getElementById("resChartEnergy"),
          seeds: document.getElementById("resChartSeeds"),
          factory: document.getElementById("resChartFactory"),
        },
        STUDIO_DATA
      );
    });
    return;
  }

  resView.classList.add("hidden");
  toolbar.classList.remove("hidden");
  legend.classList.remove("hidden");

  grid.className = `viewports-grid mode-${mode}`;
  p3d.classList.toggle("hidden", mode === "2d");
  p2d.classList.toggle("hidden", mode === "3d");
}

function loadScenario(id) {
  const scRaw = STUDIO_DATA.scenarios[id];
  if (!scRaw) return;

  // Clone scenario obstacles & nodes so parametric edits stay isolated and reversible
  const sc = {
    ...scRaw,
    obstacleAttenuation: -18.2,
    refracCoeff: -8.45,
    rxSensitivity: -92.5,
    rfFieldMode: appState.rfFieldMode,
    obstacles: (scRaw.obstacles || []).map((o) => ({ ...o })),
    nodes: scRaw.nodes.map((n) => ({ ...n })),
  };
  appState.baseObstacles = sc.obstacles.map((o) => ({ ...o }));
  appState.baseNodes = sc.nodes.map((n) => ({ ...n }));

  appState.scenarioId = id;
  appState.scenario = sc;
  appState.nodes = sc.nodes;
  appState.nodeMap = new Map(sc.nodes.map((n) => [n.id, n]));

  document.getElementById("stageTitle").textContent = sc.title;
  document.getElementById("stageSubtitle").textContent = sc.subtitle;

  // Populate seeds for scenario
  elSeed.innerHTML = "";
  sc.seeds.forEach((s) => {
    const opt = document.createElement("option");
    opt.value = s;
    opt.textContent = `Seed ${s}`;
    elSeed.appendChild(opt);
  });
  appState.seed = sc.seeds[0];

  if (!appState.nodeMap.has(appState.selectedNodeId) || appState.selectedNodeId === 1) {
    appState.selectedNodeId = sc.nodes.length > 4 ? sc.nodes[sc.nodes.length - 1].id : 2;
  }

  renderer3d.setScenario(sc);
  renderer2d.setScenario(sc);

  updateJevBoundariesUI();
  resetSimulation();
  selectNode(appState.selectedNodeId);
}

function updateJevBoundariesUI() {
  const b = engine.getDecisionBoundaries();
  const elNu = document.getElementById("lblNuStar");
  const elFl = document.getElementById("lblFlushStar");
  if (elNu) {
    elNu.textContent =
      engine.policy === "send_all" ? "Send-All (100% Cloud)" : `ν ≥ ${b.nuDirectStar.toFixed(2)} ➔ DIRECT`;
  }
  if (elFl) {
    const K = Math.round(engine.cacheLimit);
    elFl.textContent =
      engine.policy === "send_all" ? "Cache ανενεργό" : `${b.flushCount} / ${K} pkts (${b.flushPct}%)`;
  }
}

function onJevParameterChanged() {
  updateJevBoundariesUI();
  pushFogConfigToFastApi();

  if (appState.sourceMode === "replay" && appState.trace.length > 0) {
    // Live parametric re-evaluation of the real Cooja packet stream [0 .. current index]
    const targetIdx = appState.traceIdx;
    const savedPlaying = appState.playing;
    const savedClock = appState.simClockSec;

    engine.reset();
    appState.nodeLive.clear();
    appState.chartHistory = [];
    appState.lastDecision = null;
    appState.bufferedCount = 0;
    appState.savingsPct = 0.0;
    document.getElementById("eventFeed").innerHTML = "";

    const evalCount = Math.max(0, Math.min(appState.trace.length, targetIdx));
    const feedStart = Math.max(0, evalCount - 14);
    for (let i = 0; i < evalCount; i++) {
      const pkt = tupleToPacket(appState.trace[i]);
      const res = engine.processPacket(pkt);
      recordDecisionState(pkt, res, false);
      if (i >= feedStart) {
        prependFeedEntry(pkt, res);
      }
    }

    if (evalCount === 0 && appState.trace.length > 0) {
      // Preview utility bars at t=0 without advancing simulation clock
      const sampleVoI = 0.08;
      const previewU = engine.computeUtilities(sampleVoI, 0, engine.fogPressure);
      const winAct =
        engine.policy === "send_all"
          ? "DIRECT_FORWARD"
          : previewU.DIRECT_FORWARD >= previewU.CACHE && previewU.DIRECT_FORWARD >= previewU.SUMMARIZE
          ? "DIRECT_FORWARD"
          : previewU.SUMMARIZE >= previewU.CACHE
          ? "SUMMARIZE"
          : "CACHE";
      drawJevUtilityChart(chartUtility, previewU, winAct);
    }

    appState.traceIdx = evalCount;
    appState.playing = savedPlaying;
    appState.simClockSec = savedClock;

    refreshMetricsUI();
    if (evalCount > 0) refreshCharts();
    updateInspectorUI();
    renderSensorRoster();
  } else {
    renderCacheSlots();
    refreshCharts();
  }
}

function resetSimulation() {
  engine.reset();
  appState.nodeLive.clear();
  appState.activePackets = [];
  appState.chartHistory = [];
  appState.lastDecision = null;
  appState.bufferedCount = 0;
  appState.savingsPct = 0.0;
  appState.slmFlashUntil = 0;
  appState.liveCursor = 0;

  const rawTrace = appState.scenario.traces[appState.seed] || [];
  appState.trace = rawTrace;
  appState.traceIdx = 0;
  appState.simClockSec = rawTrace.length > 0 ? Math.max(0, rawTrace[0][0] - 0.4) : 0;

  elTimeline.value = "0";
  document.getElementById("eventFeed").innerHTML = "";
  document.getElementById("slmSummaryText").textContent =
    appState.sourceMode === "live"
      ? "Αναμονή ζωντανής ροής από FastAPI (fog_agent.py -> /api/live)..."
      : "Έτοιμο. Παρακολούθηση πακέτων CoAP CON POST /telemetry...";

  updateJevBoundariesUI();
  renderCacheSlots();
  refreshMetricsUI();
  refreshCharts();
  updateInspectorUI();
  renderSensorRoster();
}

function fastSeekToIndex(targetIdx) {
  resetSimulation();
  const clamped = Math.max(0, Math.min(appState.trace.length, targetIdx));
  for (let i = 0; i < clamped; i++) {
    const row = appState.trace[i];
    const pkt = tupleToPacket(row);
    const res = engine.processPacket(pkt);
    recordDecisionState(pkt, res, false);
  }
  appState.traceIdx = clamped;
  if (clamped > 0 && clamped < appState.trace.length) {
    appState.simClockSec = appState.trace[clamped][0];
  }
  refreshMetricsUI();
  refreshCharts();
  updateInspectorUI();
}

function tupleToPacket(row) {
  return {
    t_sec: row[0],
    node: row[1],
    seq: row[2],
    temp: row[3],
    vib: row[4],
    bat: row[5],
    coap_bytes: row[6],
    wsn_lat_ms: row[7],
    gt_event: row[8],
    parent: row[9],
    rssi: row[10],
    hops: row[11],
  };
}

function stepNextPacket() {
  if (appState.traceIdx >= appState.trace.length) return;
  const row = appState.trace[appState.traceIdx];
  appState.traceIdx += 1;
  appState.simClockSec = row[0];
  const pkt = tupleToPacket(row);
  handleIncomingPacket(pkt, true);
}

function injectCustomPacket(overrides) {
  const nid = appState.selectedNodeId === 1 ? 2 : appState.selectedNodeId;
  const nodeObj = appState.nodeMap.get(nid) || appState.nodes[1];
  const live = appState.nodeLive.get(nid) || {};
  const pkt = {
    t_sec: appState.simClockSec,
    node: nid,
    seq: (live.seq || 900) + 1,
    temp: overrides.temp,
    vib: overrides.vib,
    bat: 98,
    coap_bytes: 16,
    wsn_lat_ms: Math.round(28 * (nodeObj.hops || 1)),
    gt_event: overrides.gt_event || "MANUAL",
    parent: live.parent || nodeObj.parent,
    rssi: live.rssi ?? nodeObj.rssi,
    hops: live.hops || nodeObj.hops,
  };
  handleIncomingPacket(pkt, true);
}

function handleIncomingPacket(pkt, animate = true) {
  const res = engine.processPacket(pkt);
  recordDecisionState(pkt, res, animate);

  if (elChkPushApi.checked && appState.sourceMode === "replay") {
    mirrorDecisionToFastApi(pkt, res);
  }

  refreshMetricsUI();
  refreshCharts();
  if (pkt.node === appState.selectedNodeId) {
    updateInspectorUI();
  }
}

function recordDecisionState(pkt, res, animate) {
  const nowSec = performance.now() * 0.001;
  appState.lastDecision = { pkt, res };
  appState.bufferedCount = res.buffered_count;
  appState.savingsPct = engine.getSavingsPct();

  if (res.used_slm_eval || res.used_slm_summary) {
    appState.slmFlashUntil = nowSec + 1.1;
  }

  appState.nodeLive.set(pkt.node, {
    seq: pkt.seq,
    parent: pkt.parent,
    rssi: pkt.rssi,
    hops: pkt.hops,
    bat: pkt.bat ?? 100,
    lastTemp: pkt.temp,
    lastVib: pkt.vib,
    lastVoi: res.nu_k,
    lastAction: res.action,
    lastCategory: res.category || "ROUTINE",
    lastSimSec: pkt.t_sec ?? appState.simClockSec,
    lastPacketWallSec: nowSec,
  });

  appState.chartHistory.push({
    nu_k: res.nu_k,
    action: res.action,
    used_slm_eval: res.used_slm_eval,
    cumBase: engine.stats.baseline_backhaul_bytes,
    cumJev: engine.stats.total_backhaul_bytes,
  });
  if (appState.chartHistory.length > 350) {
    appState.chartHistory.shift();
  }

  if (animate) {
    spawn3DPacketAnimation(pkt.node, res.action);
    prependFeedEntry(pkt, res);
  }
}

function spawn3DPacketAnimation(sourceNodeId, action) {
  // Build dynamic RPL hop map incorporating live parent updates
  const dynMap = new Map();
  for (const n of appState.nodes) {
    const live = appState.nodeLive.get(n.id);
    dynMap.set(n.id, { ...n, parent: (live && live.parent) || n.parent });
  }
  const hopIds = buildRplHopPath(sourceNodeId, dynMap);
  const tiers = renderer3d.getTierPositions();
  const s = Math.max(0.45, Math.min(1.5, tiers.scale * 0.85));

  const hopPoints3D = hopIds.map((id) => {
    const n = appState.nodeMap.get(id) || appState.nodes[0];
    return renderer3d.toWorld(n.x, n.y, 1.1 * s);
  });
  const hopNodes2D = hopIds.map((id) => appState.nodeMap.get(id) || appState.nodes[0]);

  appState.activePackets.push({
    phase: hopPoints3D.length >= 2 ? "wsn" : "to_fog",
    t: 0.0,
    hopsCount: Math.max(1, hopPoints3D.length - 1),
    hopPoints3D,
    hopNodes2D,
    action,
  });

  if (appState.activePackets.length > 45) {
    appState.activePackets.shift();
  }
}

function prependFeedEntry(pkt, res) {
  const feed = document.getElementById("eventFeed");
  const row = document.createElement("div");
  const cls = res.action === "DIRECT_FORWARD" ? "direct" : res.action === "SUMMARIZE" ? "summarize" : "cache";
  row.className = `feed-row ${cls}`;
  const tag = res.used_slm_eval ? "SLM" : "GATE";
  row.innerHTML = `
    <span>N${pkt.node} • ${pkt.temp.toFixed(1)}°C / ${pkt.vib.toFixed(2)}g</span>
    <span>ν=${res.nu_k.toFixed(2)} (${tag}) ➔ <strong>${res.action === "DIRECT_FORWARD" ? "DIRECT" : res.action}</strong></span>
  `;
  feed.prepend(row);
  while (feed.children.length > 28) {
    feed.removeChild(feed.lastChild);
  }
}

function getNodeStatusAndFreshness(n, st, nowSec) {
  if (n.id === 1) {
    return { status: "ROOT", cls: "root", ageSec: null, ageText: "LIVE GW", isFresh: true };
  }
  if (n.unreachable) {
    return { status: "OFFLINE", cls: "crit", ageSec: null, ageText: "NO LINK", isFresh: false };
  }
  if (st.lastTemp === undefined) {
    return { status: "WAIT", cls: "wait", ageSec: null, ageText: "—", isFresh: false };
  }
  const ageSec =
    appState.sourceMode === "replay" && st.lastSimSec !== undefined
      ? Math.max(0, appState.simClockSec - st.lastSimSec)
      : Math.max(0, nowSec - (st.lastPacketWallSec || nowSec));

  const ageText =
    ageSec < 0.8 ? "μόλις τώρα" : ageSec < 60 ? `${ageSec.toFixed(1)}s πριν` : `${Math.floor(ageSec)}s πριν`;
  const ageShort = ageSec < 0.8 ? "<1s" : ageSec < 60 ? `${ageSec.toFixed(1)}s` : `${Math.floor(ageSec)}s`;

  let status = "OK";
  let cls = "ok";
  if ((st.lastVoi || 0) >= 0.70 || st.lastCategory === "CRITICAL") {
    status = "CRIT";
    cls = "crit";
  } else if ((st.lastVoi || 0) >= 0.38 || st.lastCategory === "WARNING") {
    status = "WARN";
    cls = "warn";
  }
  return { status, cls, ageSec, ageText, ageShort, isFresh: ageSec <= 4.5 };
}

function selectNode(nodeId) {
  if (!appState.nodeMap.has(nodeId)) return;
  appState.selectedNodeId = nodeId;
  updateInspectorUI();
  renderSensorRoster();
}

function updateInspectorUI() {
  const n = appState.nodeMap.get(appState.selectedNodeId);
  if (!n) return;
  const st = appState.nodeLive.get(n.id) || {};
  const nowSec = performance.now() * 0.001;
  const info = getNodeStatusAndFreshness(n, st, nowSec);

  document.getElementById("inspId").textContent = `N${n.id}`;
  document.getElementById("inspRole").textContent = n.role;
  const elType = document.getElementById("inspType");
  if (elType) elType.textContent = n.sensor_type || (n.tier === "relay" ? "RPL Mesh Relay" : "CoAP Sensor");
  document.getElementById("inspZone").textContent = n.zone;

  const elStatus = document.getElementById("inspStatus");
  if (elStatus) {
    elStatus.className = `status-chip ${info.cls}`;
    elStatus.textContent = info.status;
  }

  document.getElementById("inspParent").textContent =
    n.id === 1 ? "DODAG Root (0h)" : `N${st.parent || n.parent} (${st.hops || n.hops}h)`;
  document.getElementById("inspRssi").textContent =
    n.id === 1 ? "—" : `${st.rssi ?? n.rssi} dBm / ${n.etx}`;
  document.getElementById("inspDuty").textContent = `${n.tx_duty_pct}%`;
  document.getElementById("inspTelemetry").textContent =
    n.id === 1
      ? `Rx: ${engine.stats.total_processed} pkts`
      : st.lastTemp !== undefined
      ? `${st.lastTemp.toFixed(1)}°C · ${st.lastVib.toFixed(2)}g (#${st.seq})`
      : "Αναμονή...";
  const elFresh = document.getElementById("inspFreshness");
  if (elFresh) {
    elFresh.textContent = info.ageText;
    elFresh.style.color = info.isFresh ? "#34d399" : "#e2e8f0";
  }
  document.getElementById("inspAction").textContent =
    st.lastAction ? `${st.lastAction} (ν=${(st.lastVoi || 0).toFixed(2)})` : "—";
}

let lastRosterRenderMs = 0;
function renderSensorRoster() {
  const list = document.getElementById("sensorRosterList");
  if (!list || !appState.nodes.length) return;
  const nowSec = performance.now() * 0.001;
  const rf = appState.rosterFilter || "all";

  const filtered = appState.nodes.filter((n) => {
    if (rf === "ev") return n.domain === "outdoor_ev" || (n.zone && n.zone.includes("Car Park"));
    if (rf === "out") return n.domain && n.domain !== "indoor";
    if (rf === "in") return !n.domain || n.domain === "indoor";
    return true;
  });

  const cntLbl = document.getElementById("rosterCountLbl");
  if (cntLbl) cntLbl.textContent = String(filtered.length);

  const frag = document.createDocumentFragment();
  for (const n of filtered) {
    const st = appState.nodeLive.get(n.id) || {};
    const info = getNodeStatusAndFreshness(n, st, nowSec);
    const row = document.createElement("div");
    row.className = `roster-row${appState.selectedNodeId === n.id ? " selected" : ""}`;
    const typeShort = n.type_short || (n.tier === "root" ? "FOG-GW" : n.tier === "relay" ? "RELAY" : "IOT");
    const sentStr =
      n.id === 1
        ? `Rx ${engine.stats.total_processed}p`
        : st.lastTemp !== undefined
        ? `${st.lastTemp.toFixed(1)}°C ${st.lastVib.toFixed(2)}g`
        : "αναμονή";
    const ageCol = info.ageShort || info.ageText;
    row.innerHTML = `
      <span class="r-id"><i class="r-dot ${info.cls}"></i>N${n.id}</span>
      <span class="r-type" title="${n.sensor_type || n.role}">${typeShort}</span>
      <span class="r-sent">${sentStr}</span>
      <span class="r-age${info.isFresh ? " fresh" : ""}">${ageCol}</span>
    `;
    row.addEventListener("click", () => selectNode(n.id));
    frag.appendChild(row);
  }
  list.innerHTML = "";
  list.appendChild(frag);
}

function renderCacheSlots() {
  const bar = document.getElementById("cacheSlotsBar");
  const cap = Math.max(4, Math.min(24, appState.cacheLimit));
  bar.style.gridTemplateColumns = `repeat(${cap}, 1fr)`;
  bar.innerHTML = "";
  for (let i = 0; i < cap; i++) {
    const div = document.createElement("div");
    div.className = `cache-slot${i < appState.bufferedCount ? " filled" : ""}`;
    bar.appendChild(div);
  }
  document.getElementById("cacheCountLabel").textContent = `${appState.bufferedCount} / ${cap} πακέτα`;
}

function refreshMetricsUI() {
  const s = engine.stats;
  const totalTrace = appState.sourceMode === "replay" ? appState.trace.length : s.total_processed;
  document.getElementById("kpiPackets").textContent = `${s.total_processed} / ${totalTrace}`;
  document.getElementById("kpiSavings").textContent = `${appState.savingsPct.toFixed(1)}%`;
  document.getElementById("kpiLatency").textContent = `${engine.getMedianLatencyMs().toFixed(2)} ms`;
  document.getElementById("kpiEnergy").textContent = `${s.fog_energy_joules.toFixed(1)} J`;

  document.getElementById("cntCache").textContent = String(s.actions_caching);
  document.getElementById("cntSum").textContent = String(s.actions_summarization);
  document.getElementById("cntDirect").textContent = String(s.actions_direct_forward);
  document.getElementById("cntSlm").textContent = `${s.slm_eval_invocations + s.slm_summary_invocations} / ${s.slm_skipped_redundant}`;

  if (appState.sourceMode === "replay") {
    const pct = appState.trace.length > 0 ? (appState.traceIdx / appState.trace.length) * 100 : 0;
    elTimeline.value = pct.toFixed(1);
    elSimTime.textContent = `t = ${appState.simClockSec.toFixed(1)}s`;
    elSimProg.textContent = `${appState.traceIdx} / ${appState.trace.length} πακέτα`;
  }

  renderCacheSlots();

  const nowMs = performance.now();
  if (nowMs - lastRosterRenderMs > 320 || s.total_processed <= 2) {
    lastRosterRenderMs = nowMs;
    renderSensorRoster();
    updateInspectorUI();
  }

  if (appState.lastDecision) {
    const { pkt, res } = appState.lastDecision;
    document.getElementById("liveVoiVal").textContent = res.nu_k.toFixed(2);

    const badge = document.getElementById("liveSlmBadge");
    if (res.used_slm_eval) {
      badge.className = "slm-badge slm";
      badge.textContent = `QWEN-0.5B • ${res.wall_latency_ms.toFixed(0)} ms`;
    } else {
      badge.className = "slm-badge gate";
      badge.textContent = `FAST GATE • ${res.wall_latency_ms.toFixed(2)} ms`;
    }

    const pill = document.getElementById("liveActionPill");
    if (res.action === "DIRECT_FORWARD") {
      pill.className = "action-pill direct";
      pill.textContent = "DIRECT_FORWARD";
    } else if (res.action === "SUMMARIZE") {
      pill.className = "action-pill summarize";
      pill.textContent = "SUMMARIZE";
    } else {
      pill.className = "action-pill cache";
      pill.textContent = "CACHE";
    }

    document.getElementById("liveBytesSent").textContent =
      res.bytes_sent > 0 ? `${res.bytes_sent} B ➔ Cloud` : "0 B (Τοπικό Cache)";

    const term = document.getElementById("slmSummaryText");
    if (res.summary) {
      term.textContent = `📊 [SUMMARY]: "${res.summary}"`;
    } else if (res.action === "DIRECT_FORWARD") {
      term.textContent = `🚨 [URGENT N${pkt.node}]: ${res.diagnosis} (${pkt.temp.toFixed(1)}°C, ${pkt.vib.toFixed(2)}g)`;
    } else {
      term.textContent = `📥 [CACHE N${pkt.node}]: ${res.diagnosis} (Buffer ${res.buffered_count}/${appState.cacheLimit})`;
    }
  }
}

function refreshCharts() {
  const lastRes = appState.lastDecision ? appState.lastDecision.res : null;
  drawJevUtilityChart(chartUtility, lastRes ? lastRes.utilities : null, lastRes ? lastRes.action : "CACHE");
  drawVoiStreamChart(chartVoi, appState.chartHistory, engine.noveltyThreshold);
  drawBackhaulSavingsChart(chartBackhaul, appState.chartHistory);
}

// FastAPI Integration (/api/live, /api/telemetry/urgent, /api/telemetry/summary)
async function pingFastApi() {
  const base = elFastApiUrl.value.trim().replace(/\/+$/, "");
  try {
    const resp = await fetch(`${base}/`, { method: "GET" });
    appState.fastApiOnline = resp.ok;
  } catch {
    appState.fastApiOnline = false;
  }
  updateApiPill();
}

function updateApiPill() {
  if (appState.fastApiOnline) {
    elApiPill.className = "api-pill online";
    elApiText.textContent = appState.sourceMode === "live" ? "Live FastAPI :8000" : "FastAPI Online";
  } else if (window.location.hostname.endsWith("github.io") && appState.sourceMode === "replay") {
    elApiPill.className = "api-pill ghpages";
    elApiText.textContent = "GitHub Pages Live";
  } else {
    elApiPill.className = "api-pill offline";
    elApiText.textContent = appState.sourceMode === "live" ? "FastAPI Offline" : "Replay Mode";
  }
}

let cfgPushTimer = null;
function pushFogConfigToFastApi() {
  const hint = document.getElementById("lblJevSyncState");
  if (!appState.fastApiOnline && appState.sourceMode !== "live" && !elChkPushApi.checked) {
    if (hint) hint.textContent = "Live Επαναϋπολογισμός";
    return;
  }
  if (cfgPushTimer) clearTimeout(cfgPushTimer);
  cfgPushTimer = setTimeout(async () => {
    const base = elFastApiUrl.value.trim().replace(/\/+$/, "");
    try {
      const resp = await fetch(`${base}/api/fog/config`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          policy: engine.policy,
          novelty_threshold: engine.noveltyThreshold,
          w_v: engine.w_v,
          w_e: engine.w_e,
          w_t: engine.w_t,
          cache_limit: Math.round(engine.cacheLimit),
          fog_pressure_override: engine.fogPressure,
        }),
      });
      if (resp.ok && hint) {
        hint.textContent = "Synced ➔ Fog Agent";
      }
    } catch {
      if (hint) hint.textContent = "Live Επαναϋπολογισμός";
    }
  }, 120);
}

async function mirrorDecisionToFastApi(pkt, res) {
  const base = elFastApiUrl.value.trim().replace(/\/+$/, "");
  try {
    if (res.action === "DIRECT_FORWARD") {
      await fetch(`${base}/api/telemetry/urgent`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          node: pkt.node,
          seq: pkt.seq,
          temp: pkt.temp,
          vib: pkt.vib,
          bat: pkt.bat ?? 100,
          event: pkt.gt_event || "ANOMALY_DETECTED",
          voi_score: res.nu_k,
          timestamp: Date.now() / 1000,
        }),
      });
      appState.fastApiOnline = true;
      updateApiPill();
    } else if (res.action === "SUMMARIZE" && res.summary_payload) {
      await fetch(`${base}/api/telemetry/summary`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...res.summary_payload,
          timestamp: Date.now() / 1000,
        }),
      });
      appState.fastApiOnline = true;
      updateApiPill();
    }
  } catch {
    appState.fastApiOnline = false;
    updateApiPill();
  }
}

async function pollLiveFastApi() {
  if (appState.sourceMode !== "live") return;
  const base = elFastApiUrl.value.trim().replace(/\/+$/, "");
  try {
    const resp = await fetch(`${base}/api/live?since=${appState.liveCursor}`);
    if (!resp.ok) throw new Error("HTTP error");
    const data = await resp.json();
    appState.fastApiOnline = true;
    updateApiPill();

    if (Array.isArray(data.events) && data.events.length > 0) {
      for (const ev of data.events) {
        appState.liveCursor = Math.max(appState.liveCursor, ev.cursor || 0);
        const nodeObj = appState.nodeMap.get(ev.node) || appState.nodes[1];
        const pkt = {
          t_sec: performance.now() * 0.001,
          node: ev.node,
          seq: ev.seq || 1,
          temp: ev.temp,
          vib: ev.vib,
          bat: ev.bat ?? 100,
          parent: nodeObj.parent,
          rssi: nodeObj.rssi,
          hops: nodeObj.hops,
        };

        // Update local stats from live fog_agent stream
        engine.stats.total_processed += 1;
        const baseB = 168;
        engine.stats.baseline_backhaul_bytes += baseB;
        engine.stats.total_backhaul_bytes += ev.bytes_sent || 0;
        engine.stats.fog_wall_latency_ms += ev.wall_latency_ms || 0;
        engine.stats.latencies_ms.push(ev.wall_latency_ms || 0.07);
        if (ev.action === "DIRECT_FORWARD") engine.stats.actions_direct_forward += 1;
        else if (ev.action === "SUMMARIZE") engine.stats.actions_summarization += 1;
        else engine.stats.actions_caching += 1;
        if (ev.used_slm_eval) engine.stats.slm_eval_invocations += 1;
        else engine.stats.slm_skipped_redundant += 1;

        recordDecisionState(pkt, ev, true);
      }
      refreshMetricsUI();
      refreshCharts();
      updateInspectorUI();
    }
  } catch {
    appState.fastApiOnline = false;
    updateApiPill();
  }
}

setInterval(pollLiveFastApi, 450);

// Main 60 FPS Animation & Cooja Replay Loop
let lastFrameMs = performance.now();

function animateLoop(nowMs) {
  const dt = Math.min(0.1, (nowMs - lastFrameMs) * 0.001);
  lastFrameMs = nowMs;
  const nowSec = nowMs * 0.001;

  // Advance Cooja Replay Clock
  if (appState.sourceMode === "replay" && appState.playing && appState.trace.length > 0) {
    appState.simClockSec += dt * appState.speed * 1.45;
    let emitted = 0;
    while (
      appState.traceIdx < appState.trace.length &&
      appState.trace[appState.traceIdx][0] <= appState.simClockSec &&
      emitted < 4
    ) {
      const row = appState.trace[appState.traceIdx];
      appState.traceIdx += 1;
      emitted += 1;
      handleIncomingPacket(tupleToPacket(row), true);
    }

    // Loop smoothly when reaching end of log
    if (appState.traceIdx >= appState.trace.length && appState.activePackets.length === 0) {
      resetSimulation();
    }
  }

  // Advance 3D / 2D flying CoAP packet animations
  const remaining = [];
  for (const anim of appState.activePackets) {
    if (anim.phase === "wsn") {
      const speed = 1.65 / Math.max(1, anim.hopsCount * 0.55);
      anim.t += dt * speed;
      if (anim.t >= 1.0) {
        anim.phase = "to_fog";
        anim.t = 0.0;
      }
      remaining.push(anim);
    } else if (anim.phase === "to_fog") {
      anim.t += dt * 2.8;
      if (anim.t >= 1.0) {
        if (anim.action === "CACHE") {
          anim.phase = "cached_absorb";
          anim.t = 0.0;
        } else {
          anim.phase = "to_cloud";
          anim.t = 0.0;
        }
      }
      remaining.push(anim);
    } else if (anim.phase === "to_cloud") {
      anim.t += dt * (anim.action === "DIRECT_FORWARD" ? 2.4 : 1.7);
      if (anim.t < 1.0) remaining.push(anim);
    } else if (anim.phase === "cached_absorb") {
      anim.t += dt * 2.4;
      if (anim.t < 1.0) remaining.push(anim);
    }
  }
  appState.activePackets = remaining;

  // Render active viewports
  if (appState.viewMode === "3d" || appState.viewMode === "split") {
    renderer3d.render(appState, nowSec);
  }
  if (appState.viewMode === "2d" || appState.viewMode === "split") {
    renderer2d.render(appState, nowSec);
  }

  requestAnimationFrame(animateLoop);
}

// Boot Studio
initUI();
const defaultSc = STUDIO_DATA.scenarios.factory350_walls ? "factory350_walls" : "grid16";
elScenario.value = defaultSc;
loadScenario(defaultSc);
requestAnimationFrame(animateLoop);
