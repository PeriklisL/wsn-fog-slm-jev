/**
 * Joint Energy-Value (JEV) + Hybrid SLM Engine & Cooja MRM 2.4 GHz RF Physics
 * Exact JavaScript port of fog_node/semantic_evaluator.py, fog_node/jev_decision_engine.py,
 * and Cooja MRM ChannelModel.java Liang-Barsky obstacle ray-tracing.
 */

export class JEVSimulatorEngine {
  constructor(options = {}) {
    this.policy = options.policy || "hybrid_slm"; // hybrid_slm | heuristic_jev | always_slm | send_all
    this.w_v = options.w_v ?? 0.55;
    this.w_e = options.w_e ?? 0.20;
    this.w_t = options.w_t ?? 0.25;
    this.noveltyThreshold = options.noveltyThreshold ?? 0.25;
    this.cacheLimit = options.cacheLimit ?? 16;
    this.fogPressure = options.fogPressure ?? 0.18;

    this.T_BASELINE = 22.5;
    this.T_CRITICAL = 84.0;
    this.V_BASELINE = 0.18;
    this.V_CRITICAL = 6.5;

    this.reset();
  }

  reset() {
    this.history = new Map();
    this.cacheBuffer = [];
    this.stats = {
      total_processed: 0,
      actions_caching: 0,
      actions_summarization: 0,
      actions_direct_forward: 0,
      slm_eval_invocations: 0,
      slm_summary_invocations: 0,
      slm_skipped_redundant: 0,
      total_backhaul_bytes: 0,
      baseline_backhaul_bytes: 0,
      fog_wall_latency_ms: 0.0,
      fog_energy_joules: 0.0,
      latencies_ms: [],
    };
  }

  _computeFeatures(pkt) {
    const node = Number(pkt.node || 0);
    const temp = Number(pkt.temp ?? 24.0);
    const vib = Number(pkt.vib ?? 0.3);
    const bat = Number(pkt.bat ?? 100);

    let tempScore = 0.0;
    if (temp > this.T_BASELINE) {
      tempScore = Math.min(1.0, (temp - this.T_BASELINE) / (this.T_CRITICAL - this.T_BASELINE));
    }
    let vibScore = 0.0;
    if (vib > this.V_BASELINE) {
      vibScore = Math.min(1.0, (vib - this.V_BASELINE) / (this.V_CRITICAL - this.V_BASELINE));
    }
    const physSeverity = Math.max(tempScore, vibScore);

    let deltaScore = 0.0;
    let dt = 0.0;
    let dv = 0.0;
    const inNominal = temp <= 32.0 && vib <= 1.0;
    const nodeHist = this.history.get(node);
    if (nodeHist && nodeHist.length > 0) {
      const last = nodeHist[nodeHist.length - 1];
      dt = temp - last.temp;
      dv = vib - last.vib;
      if (inNominal) {
        // Continuous nominal micro-variation + post-spike recovery sensitivity [0.00 .. 0.38]
        deltaScore = Math.min(0.38, Math.max(Math.abs(dt) / 22.0, Math.abs(dv) / 1.4));
      } else {
        // Continuous excursion rate-of-change [0.15 .. 1.00]
        deltaScore = Math.min(1.0, Math.max(Math.abs(dt) / 26.0, Math.abs(dv) / 2.4));
      }
    }

    const noveltyScore = Math.min(1.0, 0.65 * physSeverity + 0.35 * deltaScore);

    const tDesc = temp >= 70 ? "extreme overheat" : temp >= 42 ? "moderately elevated" : temp >= 32 ? "slightly warm" : "normal";
    const vDesc = vib >= 4.5 ? "severe shock" : vib >= 1.5 ? "elevated" : "stable";
    const dDesc =
      inNominal && (Math.abs(dt) >= 10 || Math.abs(dv) >= 1.5)
        ? "recovered to nominal"
        : Math.abs(dt) >= 20 || Math.abs(dv) >= 3.0
        ? "sudden spike"
        : Math.abs(dt) >= 5 || Math.abs(dv) >= 0.6
        ? "gradual"
        : "low";

    return {
      node,
      temp,
      vib,
      bat,
      dt,
      dv,
      physSeverity,
      deltaScore,
      noveltyScore,
      tDesc,
      vDesc,
      dDesc,
      contextText: `Node ${node}: temp=${temp.toFixed(1)}C (${tDesc}), vib=${vib.toFixed(2)}g (${vDesc}), bat=${bat}%, delta=${dDesc}.`,
    };
  }

  _emulateQuantizedSLM(feats) {
    // Calibrated to Qwen2.5-0.5B-Instruct (Q4_K_M) few-shot outputs & hardware benchmarks (ablation_results.json)
    let slmNu = 0.10;
    let category = "ROUTINE";
    let diagnosis = "nominal steady-state";

    if (feats.temp >= 70.0 && feats.vib >= 3.5) {
      slmNu = 0.98;
      category = "CRITICAL";
      diagnosis = "compound thermal & mechanical fault";
    } else if (feats.temp >= 70.0) {
      slmNu = 0.95;
      category = "CRITICAL";
      diagnosis = "critical thermal hazard";
    } else if (feats.vib >= 4.2) {
      slmNu = 0.90;
      category = "CRITICAL";
      diagnosis = "severe mechanical shock fault";
    } else if (feats.temp >= 52.0 || feats.vib >= 2.6) {
      slmNu = 0.78;
      category = "CRITICAL";
      diagnosis = "high industrial excursion";
    } else if (feats.temp >= 38.0 || feats.vib >= 1.35) {
      slmNu = 0.56;
      category = "WARNING";
      diagnosis = "moderate drift detected";
    } else if (feats.noveltyScore >= this.noveltyThreshold) {
      slmNu = Number(Math.min(0.46, 0.18 + 0.65 * feats.noveltyScore).toFixed(3));
      category = slmNu >= 0.36 ? "WARNING" : "ROUTINE";
      diagnosis = slmNu >= 0.36 ? "transient step variation" : "minor sensor fluctuation (SLM verified)";
    }

    // Calibrated wall latency (~1,449 ms median) & Fog CPU energy (~23.55 J per SLM call on 4-thread Edge CPU)
    const jitter = 0.92 + ((feats.node * 17 + Math.round(feats.temp * 10)) % 19) * 0.01;
    const wallLatencyMs = Math.round(1449.6 * jitter * 100) / 100;
    const energyJoules = Math.round(23.55 * jitter * 1000) / 1000;

    return { slmNu, category, diagnosis, wallLatencyMs, energyJoules };
  }

  computeUtilities(nu_k, bufRatio, fogPressure) {
    const eCache = 0.02;
    const eSummary = 0.45 * (1.0 + 0.5 * fogPressure);
    const eDirect = 0.08;

    const cCache = 0.0;
    const cSummary = 0.20;
    const cDirect = 0.85;

    const vCache = (1.0 - nu_k) * (1.0 - 0.85 * (bufRatio * bufRatio));
    const vSummary = 0.35 + 0.45 * bufRatio + 0.20 * nu_k;
    const vDirect = 1.75 * nu_k - 0.20;

    let uCache = this.w_v * vCache - this.w_e * eCache - this.w_t * cCache;
    let uSummary = this.w_v * vSummary - this.w_e * eSummary - this.w_t * cSummary;
    let uDirect = this.w_v * vDirect - this.w_e * eDirect - this.w_t * cDirect;

    if (this.cacheBuffer.length < 2) {
      uSummary -= 0.50;
    }

    return {
      CACHE: Number(uCache.toFixed(4)),
      SUMMARIZE: Number(uSummary.toFixed(4)),
      DIRECT_FORWARD: Number(uDirect.toFixed(4)),
    };
  }

  _buildUrgentBytes(pkt, nu_k) {
    const payload = {
      node: pkt.node,
      seq: pkt.seq,
      temp: pkt.temp,
      vib: pkt.vib,
      bat: pkt.bat ?? 100,
      event: pkt.gt_event || "ANOMALY_DETECTED",
      voi_score: nu_k,
      timestamp: 1734350000.12,
    };
    return new TextEncoder().encode(JSON.stringify(payload)).length;
  }

  _buildSummaryPayload(windowItems, useSlm) {
    const nodes = Array.from(new Set(windowItems.map((m) => Number(m.node)))).sort((a, b) => a - b);
    const temps = windowItems.map((m) => Number(m.temp));
    const vibs = windowItems.map((m) => Number(m.vib));
    const alerts = windowItems.filter((m) => Number(m.voi_score || 0) >= 0.40);

    const avgTemp = temps.reduce((a, b) => a + b, 0) / temps.length;
    const maxTemp = Math.max(...temps);
    const avgVib = vibs.reduce((a, b) => a + b, 0) / vibs.length;
    const maxVib = Math.max(...vibs);
    const health = alerts.length === 0 ? "HEALTHY" : "ATTENTION_REQUIRED";

    let summaryText = "";
    if (useSlm) {
      summaryText =
        alerts.length === 0
          ? `Qwen2.5-0.5B: Nodes [${nodes.join(",")}] nominal across ${windowItems.length} samples (avg ${avgTemp.toFixed(1)}°C, ${avgVib.toFixed(2)}g).`
          : `Qwen2.5-0.5B: ${alerts.length} moderate drifts on nodes [${nodes.join(",")}]; peak ${maxTemp.toFixed(1)}°C / ${maxVib.toFixed(2)}g (${windowItems.length} msgs).`;
    } else {
      summaryText =
        alerts.length === 0
          ? `All ${nodes.length} motes operating stably within nominal thresholds (avg ${avgTemp.toFixed(1)}C, ${avgVib.toFixed(2)}g).`
          : `Observed ${alerts.length} transient drifts across nodes [${nodes.join(",")}]. Peak ${maxTemp.toFixed(1)}C, ${maxVib.toFixed(2)}g.`;
    }

    const payload = {
      window_size: windowItems.length,
      nodes_involved: nodes,
      summary_text: summaryText,
      aggregated_metrics: {
        health,
        avg_temp: Number(avgTemp.toFixed(2)),
        max_temp: Number(maxTemp.toFixed(2)),
        avg_vib: Number(avgVib.toFixed(2)),
        max_vib: Number(maxVib.toFixed(2)),
        anomalies_count: alerts.length,
      },
      timestamp: 1734350000.12,
    };

    const bytes = new TextEncoder().encode(JSON.stringify(payload)).length;
    return { payload, summaryText, bytes };
  }

  processPacket(rawPkt) {
    this.stats.total_processed += 1;

    const baselineBytes = this._buildUrgentBytes({ ...rawPkt, gt_event: "RAW_TELEMETRY" }, 0.0);
    this.stats.baseline_backhaul_bytes += baselineBytes;

    // Policy 0: Send-All Cloud Baseline
    if (this.policy === "send_all") {
      this.stats.actions_direct_forward += 1;
      this.stats.slm_skipped_redundant += 1;
      this.stats.total_backhaul_bytes += baselineBytes;
      const lat = 0.04;
      this.stats.fog_wall_latency_ms += lat;
      this.stats.latencies_ms.push(lat);

      this._pushHistory(rawPkt);
      return {
        nu_k: 1.0,
        noveltyScore: 0.0,
        action: "DIRECT_FORWARD",
        utilities: { CACHE: -0.1, SUMMARIZE: -0.2, DIRECT_FORWARD: 1.0 },
        used_slm_eval: false,
        used_slm_summary: false,
        category: "RAW_CLOUD",
        diagnosis: "Send-All baseline (no Fog filtering)",
        wall_latency_ms: lat,
        energy_joules: 0.0001,
        bytes_sent: baselineBytes,
        baseline_bytes: baselineBytes,
        buffered_count: 0,
        summary: null,
        summary_payload: null,
      };
    }

    const feats = this._computeFeatures(rawPkt);
    const invokeSlm =
      this.policy === "always_slm" ||
      (this.policy === "hybrid_slm" && feats.noveltyScore >= this.noveltyThreshold);

    let nu_k = 0.08;
    let category = "ROUTINE";
    let diagnosis = "nominal steady-state (fast edge gate)";
    let wallLatencyMs = 0.07;
    let energyJoules = 0.0003;

    if (invokeSlm) {
      this.stats.slm_eval_invocations += 1;
      const slmOut = this._emulateQuantizedSLM(feats);
      const statNu = 1.0 / (1.0 + Math.exp(-6.5 * (feats.noveltyScore - 0.38)));
      nu_k = Number(Math.min(1.0, Math.max(0.05, 0.72 * slmOut.slmNu + 0.28 * statNu)).toFixed(4));
      category = slmOut.category;
      diagnosis = slmOut.diagnosis;
      wallLatencyMs = slmOut.wallLatencyMs;
      energyJoules = slmOut.energyJoules;
    } else {
      this.stats.slm_skipped_redundant += 1;
      const sig = 1.0 / (1.0 + Math.exp(-6.5 * (feats.noveltyScore - 0.48)));
      nu_k = Number(Math.min(1.0, Math.max(0.05, sig)).toFixed(4));
      category = nu_k < 0.40 ? "ROUTINE" : nu_k < 0.75 ? "WARNING" : "CRITICAL";
      wallLatencyMs = this.policy === "heuristic_jev" ? 0.04 : 0.07;
      energyJoules = 0.0003;
    }

    this._pushHistory(rawPkt);

    const enriched = { ...rawPkt, voi_score: nu_k };
    const bufRatio = Math.min(1.0, this.cacheBuffer.length / Math.max(1, this.cacheLimit));
    const utilities = this.computeUtilities(nu_k, bufRatio, this.fogPressure);

    // Force summarize if cache hits limit and packet isn't critical
    let action = "CACHE";
    if (utilities.DIRECT_FORWARD >= utilities.CACHE && utilities.DIRECT_FORWARD >= utilities.SUMMARIZE) {
      action = "DIRECT_FORWARD";
    } else if (
      (utilities.SUMMARIZE >= utilities.CACHE && utilities.SUMMARIZE >= utilities.DIRECT_FORWARD) ||
      this.cacheBuffer.length >= this.cacheLimit
    ) {
      action = "SUMMARIZE";
    }

    let bytesSent = 0;
    let summaryText = null;
    let summaryPayload = null;
    let usedSlmSummary = false;

    if (action === "DIRECT_FORWARD") {
      this.stats.actions_direct_forward += 1;
      energyJoules += 0.005;
      bytesSent = this._buildUrgentBytes(rawPkt, nu_k);
      this.stats.total_backhaul_bytes += bytesSent;
    } else if (action === "SUMMARIZE") {
      this.stats.actions_summarization += 1;
      this.cacheBuffer.push(enriched);
      usedSlmSummary = this.policy === "hybrid_slm" || this.policy === "always_slm";
      if (usedSlmSummary) {
        this.stats.slm_summary_invocations += 1;
        wallLatencyMs += 1180.0;
        energyJoules += 16.4;
      }
      energyJoules += 0.005;
      const sumRes = this._buildSummaryPayload(this.cacheBuffer, usedSlmSummary);
      bytesSent = sumRes.bytes;
      summaryText = sumRes.summaryText;
      summaryPayload = sumRes.payload;
      this.stats.total_backhaul_bytes += bytesSent;
      this.cacheBuffer = [];
    } else {
      this.stats.actions_caching += 1;
      energyJoules += 0.0001;
      this.cacheBuffer.push(enriched);
      bytesSent = 0;
    }

    this.stats.fog_wall_latency_ms += wallLatencyMs;
    this.stats.fog_energy_joules += energyJoules;
    this.stats.latencies_ms.push(wallLatencyMs);

    return {
      nu_k,
      noveltyScore: Number(feats.noveltyScore.toFixed(3)),
      contextText: feats.contextText,
      action,
      utilities,
      used_slm_eval: invokeSlm,
      used_slm_summary: usedSlmSummary,
      category,
      diagnosis,
      wall_latency_ms: Number(wallLatencyMs.toFixed(2)),
      energy_joules: Number(energyJoules.toFixed(4)),
      bytes_sent: bytesSent,
      baseline_bytes: baselineBytes,
      buffered_count: this.cacheBuffer.length,
      summary: summaryText,
      summary_payload: summaryPayload,
    };
  }

  _pushHistory(pkt) {
    const node = Number(pkt.node || 0);
    if (!this.history.has(node)) {
      this.history.set(node, []);
    }
    const arr = this.history.get(node);
    arr.push({ temp: Number(pkt.temp), vib: Number(pkt.vib) });
    if (arr.length > 20) arr.shift();
  }

  getSavingsPct() {
    if (this.stats.baseline_backhaul_bytes <= 0) return 0.0;
    return (
      ((this.stats.baseline_backhaul_bytes - this.stats.total_backhaul_bytes) /
        this.stats.baseline_backhaul_bytes) *
      100.0
    );
  }

  getDecisionBoundaries() {
    if (this.policy === "send_all") {
      return { nuDirectStar: 0.0, flushCount: 1, flushPct: 0 };
    }
    // 1. Solve U(DIRECT_FORWARD) >= U(CACHE) at bufRatio = 0:
    // w_v * (1.75 * nu - 0.20) - w_e * 0.08 - w_t * 0.85 >= w_v * (1 - nu) - w_e * 0.02
    // w_v * 2.75 * nu >= 1.20 * w_v + 0.06 * w_e + 0.85 * w_t
    const wv = Math.max(0.01, this.w_v);
    const nuStar = Math.min(1.0, Math.max(0.05, (1.20 * wv + 0.06 * this.w_e + 0.85 * this.w_t) / (2.75 * wv)));

    // 2. Find buffer fill count k in [2 .. K] where U(SUMMARIZE) >= U(CACHE) for routine nu_k = 0.07
    const K = Math.max(4, Math.round(this.cacheLimit));
    let flushCount = K;
    const nuRoutine = 0.07;
    const eSummary = 0.45 * (1.0 + 0.5 * this.fogPressure);
    for (let k = 2; k <= K; k++) {
      const r = Math.min(1.0, k / K);
      const uCache = wv * (1.0 - nuRoutine) * (1.0 - 0.85 * r * r) - this.w_e * 0.02;
      const uSum = wv * (0.35 + 0.45 * r + 0.20 * nuRoutine) - this.w_e * eSummary - this.w_t * 0.20;
      if (uSum >= uCache) {
        flushCount = k;
        break;
      }
    }
    return {
      nuDirectStar: Number(nuStar.toFixed(2)),
      flushCount,
      flushPct: Math.round((flushCount / K) * 100),
    };
  }

  getMedianLatencyMs() {
    const arr = this.stats.latencies_ms;
    if (!arr.length) return 0.0;
    const sorted = [...arr].sort((a, b) => a - b);
    return sorted[Math.floor(sorted.length * 0.5)];
  }
}

/**
 * Liang-Barsky exact intersection length of 2D ray (x1,y1)->(x2,y2) through obstacle box.
 */
export function segmentRectIntersectionLen(x1, y1, x2, y2, rect) {
  const rx = rect.x;
  const ry = rect.y;
  const rw = rect.w;
  const rh = rect.h;
  const dx = x2 - x1;
  const dy = y2 - y1;
  const p = [-dx, dx, -dy, dy];
  const q = [x1 - rx, rx + rw - x1, y1 - ry, ry + rh - y1];
  let u1 = 0.0;
  let u2 = 1.0;
  for (let i = 0; i < 4; i++) {
    const pi = p[i];
    const qi = q[i];
    if (Math.abs(pi) < 1e-12) {
      if (qi < 0) return 0.0;
    } else {
      const t = qi / pi;
      if (pi < 0) {
        if (t > u2) return 0.0;
        if (t > u1) u1 = t;
      } else {
        if (t < u1) return 0.0;
        if (t < u2) u2 = t;
      }
    }
  }
  if (u1 >= u2) return 0.0;
  return (u2 - u1) * Math.hypot(dx, dy);
}

export function computePairRssi(x1, y1, x2, y2, scenario) {
  const dist = Math.max(0.6, Math.hypot(x2 - x1, y2 - y1));

  if (scenario.radio_model === "UDGM") {
    if (dist > scenario.tx_range * 1.15) return -104.0;
    return Math.max(-96.0, Math.min(-52.0, -58.0 - 0.82 * dist));
  }

  const txPower = scenario.tx_power ?? 0.0;
  const sysGain = scenario.mrm_sys_gain ?? -14.0;
  const refrac = scenario.refracCoeff ?? -8.45;
  const atten = scenario.obstacleAttenuation ?? -18.2;
  const fspl = txPower - 40.044 - 20.0 * Math.log10(dist) + sysGain;

  let wallLoss = 0.0;
  for (const ob of scenario.obstacles || []) {
    if (ob.kind === "Outer Perimeter") continue;
    const inter = segmentRectIntersectionLen(x1, y1, x2, y2, ob);
    if (inter > 1e-4) {
      const mult =
        ob.attenMult ??
        (ob.kind.includes("Steel")
          ? 1.45
          : ob.kind.includes("Firewall") || ob.kind.includes("Cold")
          ? 1.2
          : 1.0);
      wallLoss += (refrac + atten * inter) * mult;
    }
  }
  return Math.max(-145.0, Math.min(-45.0, fspl + wallLoss));
}

/**
 * Computes IEEE 802.15.4 2.4 GHz RSSI (dBm) from Gateway (gx, gy) or best relay to (px, py),
 * matching Cooja MRM ChannelModel.java FSPL + wall refraction (-6.5 dB) + attenuation (-14 dB/m).
 */
export function computeCoojaRssi(px, py, scenario) {
  const root = scenario.nodes[0];
  const gx = root.x;
  const gy = root.y;
  const dist = Math.max(0.6, Math.hypot(px - gx, py - gy));

  if (scenario.radio_model === "UDGM") {
    // Smooth UDGM coverage representation (R_tx = 40m 1-hop, 60m interference, multi-hop relay boost)
    let bestRssi = -58.0 - 0.82 * dist;
    for (const n of scenario.nodes) {
      if (n.tier === "relay") {
        const dRelay = Math.max(0.6, Math.hypot(px - n.x, py - n.y));
        if (dRelay <= scenario.tx_range) {
          bestRssi = Math.max(bestRssi, -63.0 - 0.72 * dRelay);
        }
      }
    }
    return Math.max(-102.0, Math.min(-52.0, bestRssi));
  }

  let best = computePairRssi(gx, gy, px, py, scenario);
  if (scenario.rfFieldMode === "mesh") {
    for (const n of scenario.nodes) {
      if (n.tier === "relay" && !n.unreachable) {
        const r = computePairRssi(n.x, n.y, px, py, scenario);
        if (r > best) best = r;
      }
    }
  }
  return Math.max(-108.0, Math.min(-48.0, best));
}

/**
 * Dynamically recomputes the multi-hop RPL MRHOF DODAG tree from Root N1
 * whenever obstacles or MRM parameters are modified in the Studio.
 */
export function recomputeRplTopology(nodes, scenario) {
  const rxSens = scenario.rxSensitivity ?? -92.5;
  const rankCost = new Map();
  const hopsMap = new Map();
  const parentMap = new Map();
  const rssiMap = new Map();
  const etxMap = new Map();

  for (const n of nodes) {
    rankCost.set(n.id, n.id === 1 ? 0.0 : Infinity);
    hopsMap.set(n.id, n.id === 1 ? 0 : 99);
    parentMap.set(n.id, n.id === 1 ? 0 : 0);
    rssiMap.set(n.id, n.id === 1 ? 0 : -120.0);
    etxMap.set(n.id, n.id === 1 ? 1.0 : 99.0);
  }

  const visited = new Set();
  for (let step = 0; step < nodes.length; step++) {
    let bestId = null;
    let bestCost = Infinity;
    for (const n of nodes) {
      if (!visited.has(n.id) && rankCost.get(n.id) < bestCost) {
        bestCost = rankCost.get(n.id);
        bestId = n.id;
      }
    }
    if (bestId === null || bestCost === Infinity) break;
    visited.add(bestId);
    const u = nodes.find((x) => x.id === bestId);

    for (const v of nodes) {
      if (visited.has(v.id) || v.id === 1) continue;
      const rssi = computePairRssi(v.x, v.y, u.x, u.y, scenario);
      if (rssi < rxSens) continue;

      // Link ETX scales smoothly near sensitivity threshold (MRHOF)
      const margin = Math.max(0.0, rssi - rxSens);
      const linkEtx = margin >= 8.0 ? 1.04 : 1.04 + Math.pow((8.0 - margin) / 8.0, 2) * 2.2;
      const candCost = bestCost + linkEtx;

      if (candCost < rankCost.get(v.id)) {
        rankCost.set(v.id, candCost);
        parentMap.set(v.id, u.id);
        hopsMap.set(v.id, hopsMap.get(u.id) + 1);
        rssiMap.set(v.id, Number(rssi.toFixed(1)));
        etxMap.set(v.id, Number(linkEtx.toFixed(2)));
      }
    }
  }

  for (const n of nodes) {
    if (n.id === 1) continue;
    const pid = parentMap.get(n.id);
    if (pid > 0) {
      n.parent = pid;
      n.hops = hopsMap.get(n.id);
      n.rssi = rssiMap.get(n.id);
      n.etx = etxMap.get(n.id);
      n.unreachable = false;
    } else {
      n.parent = 0;
      n.hops = 0;
      n.rssi = -120.0;
      n.etx = 99.0;
      n.unreachable = true;
    }
  }
}

/**
 * Exports the current parametric factory layout & obstacles as a ready-to-run Cooja .csc XML file.
 */
export function exportCoojaCsc(nodes, scenario, seed = 101) {
  const txPower = (scenario.tx_power ?? 0.0).toFixed(1);
  const rxSens = (scenario.rxSensitivity ?? -92.5).toFixed(1);
  const refrac = (scenario.refracCoeff ?? -8.45).toFixed(2);
  const atten = (scenario.obstacleAttenuation ?? -18.2).toFixed(1);
  const sysGain = (scenario.mrm_sys_gain ?? -11.5).toFixed(1);

  const obstXml = (scenario.obstacles || [])
    .map((ob) => `        <obst>${ob.x.toFixed(2)};${ob.y.toFixed(2)};${ob.w.toFixed(2)};${ob.h.toFixed(2)}</obst>`)
    .join("\n");

  const motesXml = nodes
    .map(
      (n) => `      <!-- Node ${n.id}: ${n.role} (${n.zone}) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="${n.x.toFixed(2)}" y="${n.y.toFixed(2)}" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>${n.id}</id></interface_config>
      </mote>`
    )
    .join("\n");

  const safeTitle = String(scenario.title || "Parametric Factory").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  return `<?xml version="1.0" encoding="UTF-8"?>
<simconf version="2022112801">
  <simulation>
    <title>${safeTitle} (Custom Parametric)</title>
    <randomseed>${seed}</randomseed>
    <motedelay_us>1000000</motedelay_us>
    <radiomedium>
      org.contikios.mrm.MRM
      <frequency value="2400.0" />
      <tx_power value="${txPower}" />
      <rx_sensitivity value="${rxSens}" />
      <bg_noise_mean value="-100.0" />
      <bg_noise_var value="1.5" />
      <snr_threshold value="6.0" />
      <system_gain_mean value="${sysGain}" />
      <system_gain_var value="1.2" />
      <rt_disallow_direct_path value="false" />
      <rt_ignore_non_direct value="false" />
      <rt_fspl_on_total_length value="true" />
      <rt_max_rays value="2" />
      <rt_max_refractions value="2" />
      <rt_max_reflections value="0" />
      <rt_max_diffractions value="0" />
      <rt_refrac_coefficient value="${refrac}" />
      <rt_reflec_coefficient value="-5.0" />
      <obstacle_attenuation value="${atten}" />
      <captureEffect value="true" />
      <obstacles>
${obstXml}
      </obstacles>
    </radiomedium>
    <events>
      <logoutput>80000</logoutput>
    </events>
    <motetype>
      org.contikios.cooja.contikimote.ContikiMoteType
      <description>Parametric CoAP Sensor Node</description>
      <source>[CONFIG_DIR]/sensor-node.c</source>
      <commands>$(MAKE) -j$(CPUS) sensor-node.cooja TARGET=cooja</commands>
      <firmware>[CONFIG_DIR]/build/cooja/sensor-node.cooja</firmware>
      <moteinterface>org.contikios.cooja.interfaces.Position</moteinterface>
      <moteinterface>org.contikios.cooja.interfaces.Battery</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiVib</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiMoteID</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiRS232</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiBeeper</moteinterface>
      <moteinterface>org.contikios.cooja.interfaces.RimeAddress</moteinterface>
      <moteinterface>org.contikios.cooja.interfaces.IPAddress</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiRadio</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiButton</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiPIR</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiClock</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiLED</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiCFS</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiEEPROM</moteinterface>
      <moteinterface>org.contikios.cooja.interfaces.Mote2MoteRelations</moteinterface>
      <moteinterface>org.contikios.cooja.interfaces.MoteAttributes</moteinterface>
${motesXml}
    </motetype>
  </simulation>
</simconf>`;
}

export function rssiToColor(rssiDbm) {
  // Maps [-100, -55] dBm -> vibrant RF Studio palette (deep navy -> blue -> cyan -> emerald -> amber/gold)
  const t = Math.max(0, Math.min(1, (rssiDbm + 100) / 44));
  if (t < 0.25) {
    const k = t / 0.25;
    return [0.07 + 0.08 * k, 0.11 + 0.22 * k, 0.25 + 0.45 * k];
  } else if (t < 0.55) {
    const k = (t - 0.25) / 0.30;
    return [0.15 - 0.08 * k, 0.33 + 0.42 * k, 0.70 + 0.20 * k];
  } else if (t < 0.80) {
    const k = (t - 0.55) / 0.25;
    return [0.07 + 0.35 * k, 0.75 + 0.13 * k, 0.90 - 0.48 * k];
  } else {
    const k = (t - 0.80) / 0.20;
    return [0.42 + 0.54 * k, 0.88 - 0.16 * k, 0.42 - 0.30 * k];
  }
}

/**
 * Builds the multi-hop RPL node ID path [sourceId, parent1, ..., 1] with cycle protection.
 */
export function buildRplHopPath(sourceId, nodeMap) {
  const path = [sourceId];
  const visited = new Set([sourceId]);
  let curr = nodeMap.get(sourceId);
  while (curr && curr.id !== 1 && curr.parent > 0 && !visited.has(curr.parent)) {
    path.push(curr.parent);
    visited.add(curr.parent);
    curr = nodeMap.get(curr.parent);
    if (path.length > 12) break;
  }
  if (path[path.length - 1] !== 1 && nodeMap.has(1)) {
    path.push(1);
  }
  return path;
}
