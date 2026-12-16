/**
 * Main Controller for WSN-Fog-SLM 3D Studio
 * Connects Cooja Multi-Hop WSN Topologies (1), Fog SLM + JEV Decision Engine (2),
 * and Live Charts / FastAPI Cloud Backend / 5-Seed Experimental Benchmarks (3).
 */

import { STUDIO_DATA } from "./data.js";
import {
  JEVSimulatorEngine,
  buildRplHopPath,
  recomputeRplTopology,
  exportCoojaCsc,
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
  "grid16",
  "factory1000_walls",
  "factory1000_open",
  "factory200_walls",
  "factory200_open",
];

// Application State
const appState = {
  scenarioId: "grid16",
  seed: "101",
  viewMode: "3d", // 3d | split | 2d | results
  sourceMode: "replay", // replay | live
  playing: true,
  speed: 1.0,

  scenario: null,
  nodes: [],
  nodeMap: new Map(),
  nodeLive: new Map(),
  selectedNodeId: 4,

  trace: [],
  traceIdx: 0,
  simClockSec: 0,

  activePackets: [],
  chartHistory: [],
  lastDecision: null,
  bufferedCount: 0,
  cacheLimit: 8,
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
  cacheLimit: 8,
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
  (nodeId) => selectNode(nodeId),
  (mx, my, tool) => handleMapObstacleAction(mx, my, tool)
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
    resetSimulation();
  });

  // JEV Parameter Sliders
  const bindSlider = (id, labelId, prop, fmt = (v) => v.toFixed(2)) => {
    const rng = document.getElementById(id);
    const lbl = document.getElementById(labelId);
    rng.addEventListener("input", () => {
      const val = Number(rng.value);
      engine[prop] = val;
      if (prop === "cacheLimit") {
        appState.cacheLimit = val;
        renderCacheSlots();
      }
      lbl.textContent = fmt(val);
    });
  };

  bindSlider("rngTau", "valTau", "noveltyThreshold");
  bindSlider("rngWv", "valWv", "w_v");
  bindSlider("rngWe", "valWe", "w_e");
  bindSlider("rngWt", "valWt", "w_t");
  bindSlider("rngCacheK", "valCacheK", "cacheLimit", (v) => String(Math.round(v)));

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

  const btnXray = document.getElementById("btnToggleXray");
  btnXray.addEventListener("click", () => {
    renderer3d.setWallXray(!renderer3d.wallXray);
    btnXray.classList.toggle("active", renderer3d.wallXray);
  });

  const btnLabels = document.getElementById("btnToggleLabels");
  btnLabels.addEventListener("click", () => {
    renderer3d.showLabels = !renderer3d.showLabels;
    btnLabels.classList.toggle("active", renderer3d.showLabels);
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

  // 4. Parametric Obstacle Builder & MRM Sliders
  document.querySelectorAll("#builderTools .tool-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#builderTools .tool-pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const tool = btn.dataset.tool;
      renderer2d.activeTool = tool;
      if (tool !== "select" && appState.viewMode === "3d") {
        setViewMode("split");
      }
    });
  });

  const rngAtten = document.getElementById("rngMrmAtten");
  const valAtten = document.getElementById("valMrmAtten");
  rngAtten.addEventListener("input", () => {
    const v = Number(rngAtten.value);
    valAtten.textContent = v.toFixed(1);
    if (appState.scenario) {
      appState.scenario.obstacleAttenuation = v;
      applyParametricEnvironmentChange();
    }
  });

  const rngSens = document.getElementById("rngRxSens");
  const valSens = document.getElementById("valRxSens");
  rngSens.addEventListener("input", () => {
    const v = Number(rngSens.value);
    valSens.textContent = v.toFixed(1);
    if (appState.scenario) {
      appState.scenario.rxSensitivity = v;
      applyParametricEnvironmentChange();
    }
  });

  document.getElementById("btnAddCorridorBlock").addEventListener("click", () => {
    if (!appState.scenario) return;
    const sc = appState.scenario;
    const x = sc.width >= 150 ? 52.0 : sc.width * 0.45;
    const y = sc.height >= 40 ? 21.5 : sc.height * 0.42;
    const w = sc.width >= 150 ? 4.0 : 2.2;
    const h = sc.width >= 150 ? 7.0 : 3.5;
    sc.obstacles.push({ x, y, w, h, z: 3.8, kind: "Steel CNC Block", custom: true });
    applyParametricEnvironmentChange();
  });

  document.getElementById("btnClearCustomObst").addEventListener("click", () => {
    if (!appState.scenario || !appState.baseObstacles) return;
    appState.scenario.obstacles = appState.baseObstacles.map((o) => ({ ...o }));
    appState.scenario.obstacleAttenuation = -14.0;
    appState.scenario.rxSensitivity = -92.5;
    rngAtten.value = "-14";
    valAtten.textContent = "-14.0";
    rngSens.value = "-92.5";
    valSens.textContent = "-92.5";
    appState.nodes = appState.baseNodes.map((n) => ({ ...n }));
    appState.nodeMap = new Map(appState.nodes.map((n) => [n.id, n]));
    applyParametricEnvironmentChange(false);
  });

  document.getElementById("btnExportCsc").addEventListener("click", () => {
    if (!appState.scenario) return;
    const xml = exportCoojaCsc(appState.nodes, appState.scenario, Number(appState.seed) || 101);
    const blob = new Blob([xml], { type: "application/xml" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `simulation_parametric_${appState.scenarioId}.csc`;
    a.click();
    URL.revokeObjectURL(a.href);
  });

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
  const rows = [
    ["1,000 m² Open Hall (40×25m)", "16", `${(f1.open.overall_pdr * 100).toFixed(1)}%`, `${f1.open.latency_p50_ms} ms`, `${f1.open.latency_p95_ms} ms`, "1 hop", "factory1000_open"],
    ["1,000 m² Walled Factory (MRM)", "16", `${(f1.walled.overall_pdr * 100).toFixed(1)}%`, `${f1.walled.latency_p50_ms} ms`, `${f1.walled.latency_p95_ms} ms`, "1–3 hops", "factory1000_walls"],
    ["10,000 m² Open Hall (200×50m)", "28", `${(f2.open.overall_pdr * 100).toFixed(1)}%`, `${f2.open.latency_p50_ms} ms`, `${f2.open.latency_p95_ms} ms`, "1–2 hops", "factory200_open"],
    ["10,000 m² Walled Megafactory", "28", `${(f2.walled.overall_pdr * 100).toFixed(1)}%`, `${f2.walled.latency_p50_ms} ms`, `${f2.walled.latency_p95_ms} ms`, "1–7 hops", "factory200_walls"],
  ];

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
    obstacleAttenuation: -14.0,
    refracCoeff: -6.5,
    rxSensitivity: -92.5,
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

  resetSimulation();
  selectNode(appState.selectedNodeId);
}

function handleMapObstacleAction(mx, my, tool) {
  const sc = appState.scenario;
  if (!sc) return;

  if (tool === "erase") {
    const idx = sc.obstacles.findIndex(
      (ob) => ob.kind !== "Outer Perimeter" && mx >= ob.x - 1.0 && mx <= ob.x + ob.w + 1.0 && my >= ob.y - 1.0 && my <= ob.y + ob.h + 1.0
    );
    if (idx !== -1) {
      sc.obstacles.splice(idx, 1);
      applyParametricEnvironmentChange();
    }
    return;
  }

  const scale = sc.width >= 150 ? 1.0 : sc.width <= 50 ? 0.45 : 0.7;
  let newOb = null;
  if (tool === "wall") {
    const w = 10.0 * scale, h = 1.2 * scale;
    newOb = { x: mx - w * 0.5, y: my - h * 0.5, w, h, z: 4.5, kind: "Concrete Wall", custom: true };
  } else if (tool === "firewall") {
    const w = 1.4 * scale, h = 10.0 * scale;
    newOb = { x: mx - w * 0.5, y: my - h * 0.5, w, h, z: 5.2, kind: "Heavy Firewall", custom: true };
  } else if (tool === "steel") {
    const w = 6.5 * scale, h = 5.5 * scale;
    newOb = { x: mx - w * 0.5, y: my - h * 0.5, w, h, z: 3.6, kind: "Steel CNC Block", custom: true };
  }

  if (newOb) {
    newOb.x = Math.max(0.5, Math.min(sc.width - newOb.w - 0.5, newOb.x));
    newOb.y = Math.max(0.5, Math.min(sc.height - newOb.h - 0.5, newOb.y));
    sc.obstacles.push(newOb);
    applyParametricEnvironmentChange();
  }
}

function applyParametricEnvironmentChange(recomputeRpl = true) {
  if (!appState.scenario) return;
  if (recomputeRpl) {
    recomputeRplTopology(appState.nodes, appState.scenario);
    for (const [nid, live] of appState.nodeLive.entries()) {
      const n = appState.nodeMap.get(nid);
      if (n) {
        live.parent = n.parent;
        live.hops = n.hops;
        live.rssi = n.rssi;
      }
    }
  }
  renderer3d.refreshEnvironment();
  renderer2d.refreshEnvironment();
  updateInspectorUI();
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

  renderCacheSlots();
  refreshMetricsUI();
  refreshCharts();
  updateInspectorUI();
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
    lastTemp: pkt.temp,
    lastVib: pkt.vib,
    lastVoi: res.nu_k,
    lastAction: res.action,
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

function selectNode(nodeId) {
  if (!appState.nodeMap.has(nodeId)) return;
  appState.selectedNodeId = nodeId;
  updateInspectorUI();
}

function updateInspectorUI() {
  const n = appState.nodeMap.get(appState.selectedNodeId);
  if (!n) return;
  const st = appState.nodeLive.get(n.id) || {};

  document.getElementById("inspId").textContent = `N${n.id}`;
  document.getElementById("inspRole").textContent = n.role;
  document.getElementById("inspZone").textContent = n.zone;
  document.getElementById("inspParent").textContent = n.id === 1 ? "DODAG Root" : `N${st.parent || n.parent}`;
  document.getElementById("inspHops").textContent = n.id === 1 ? "0 (Gateway)" : String(st.hops || n.hops);
  document.getElementById("inspRssi").textContent =
    n.id === 1 ? "—" : `${st.rssi ?? n.rssi} dBm / ${n.etx}`;
  document.getElementById("inspDuty").textContent = `${n.tx_duty_pct}%`;
  document.getElementById("inspTelemetry").textContent =
    st.lastTemp !== undefined ? `${st.lastTemp.toFixed(1)}°C | ${st.lastVib.toFixed(2)}g` : "Αναμονή...";
  document.getElementById("inspAction").textContent =
    st.lastAction ? `${st.lastAction} (ν=${(st.lastVoi || 0).toFixed(2)})` : "—";
}

function renderCacheSlots() {
  const bar = document.getElementById("cacheSlotsBar");
  const cap = Math.max(4, Math.min(14, appState.cacheLimit));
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
loadScenario("grid16");
requestAnimationFrame(animateLoop);
