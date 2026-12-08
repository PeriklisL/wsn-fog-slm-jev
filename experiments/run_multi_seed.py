"""
Multi-Seed Automated Cooja + Real SLM Ablation & Statistical Evaluation Suite.

Compares 4 policies across multiple independent Cooja random seeds:
  1. Send-All (Cloud-Only Baseline)
  2. Heuristic + JEV (No SLM ablation)
  3. Always-SLM (Indiscriminate SLM on every packet -> computational/energy saturation)
  4. Hybrid SLM + JEV (Proposed Agentic Edge Framework)

Computes WSN PDR, WSN multi-hop latency (p50/p95), Energest TX duty cycle,
Fog backhaul savings, Fog CPU/Energy (Joules), and Anomaly Detection F1-Score
with IQR and 95% bootstrap confidence intervals.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from typing import Any, Dict, List, Tuple

import matplotlib.pyplot as plt
import numpy as np

# Ensure workspace root is in python path
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT_DIR)

from fog_node.jev_decision_engine import JEVDecisionEngine
from fog_node.slm_engine import SLMEngine

COOJA_JAR_DIR = os.path.join(ROOT_DIR, "contiki-ng", "tools", "cooja")
BASE_CSC = os.path.join(ROOT_DIR, "wsn", "simulation.csc")
LOGS_DIR = os.path.join(ROOT_DIR, "experiments", "logs")


def bootstrap_ci(values: List[float], n_boot: int = 2000, ci: float = 95.0) -> Tuple[float, float, float]:
    """Returns (median, ci_low, ci_high) using non-parametric bootstrap."""
    arr = np.asarray(values, dtype=float)
    if len(arr) == 0:
        return 0.0, 0.0, 0.0
    med = float(np.median(arr))
    if len(arr) == 1:
        return med, med, med
    rng = np.random.default_rng(42)
    medians = [float(np.median(rng.choice(arr, size=len(arr), replace=True))) for _ in range(n_boot)]
    alpha = (100.0 - ci) / 2.0
    return med, float(np.percentile(medians, alpha)), float(np.percentile(medians, 100.0 - alpha))


def run_cooja_seed(seed: int, skip_compile: bool = False) -> str:
    """Runs Cooja headless for a specific random seed and saves the testlog."""
    os.makedirs(LOGS_DIR, exist_ok=True)
    out_log = os.path.join(LOGS_DIR, f"seed_{seed}.testlog")
    tmp_csc = os.path.join(ROOT_DIR, "wsn", f".tmp_sim_{seed}.csc")

    with open(BASE_CSC, "r", encoding="utf-8") as f:
        csc_xml = f.read()

    csc_xml = re.sub(
        r"<randomseed>\d+</randomseed>",
        f"<randomseed>{seed}</randomseed>",
        csc_xml,
    )
    if skip_compile:
        # Remove 'make clean' so pre-compiled cooja firmware is reused rapidly
        csc_xml = csc_xml.replace("$(MAKE) TARGET=cooja clean&#x0A;", "")

    with open(tmp_csc, "w", encoding="utf-8") as f:
        f.write(csc_xml)

    container_csc = f"/home/user/workspace/wsn/.tmp_sim_{seed}.csc"
    cmd = [
        os.path.join(ROOT_DIR, "scripts", "run_contiki.sh"),
        "bash",
        "-c",
        f"cd /home/user/contiki-ng/tools/cooja && java -jar build/libs/cooja.jar --no-gui --autostart {container_csc}",
    ]

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        src_log = os.path.join(COOJA_JAR_DIR, "COOJA.testlog")
        shutil.copy2(src_log, out_log)
    finally:
        if os.path.exists(tmp_csc):
            os.remove(tmp_csc)

    return out_log


def parse_cooja_log(log_path: str) -> Dict[str, Any]:
    """Parses telemetry packets, ground-truth labels, WSN latencies, PDR, and Energest."""
    tx_times: Dict[Tuple[int, int], Tuple[float, str]] = {}
    rx_times: Dict[Tuple[int, int], float] = {}
    packets: List[Dict[str, Any]] = []
    energest_latest: Dict[int, Dict[str, float]] = {}

    tx_re = re.compile(r"^([\d.]+)\s+MTR\|TX\|(\d+)\|(\d+)\|(\w+)")
    rx_re = re.compile(r"^([\d.]+)\s+MTR\|RX\|(\d+)\|(\d+)")
    fog_re = re.compile(r"\[FOG_INPUT\]\s*(\{.*\})")
    eng_re = re.compile(r"MTR\|ENERGY\|(\d+)\|(\d+)\|(\d+)\|(\d+)\|(\d+)\|(\d+)")

    with open(log_path, "r", encoding="utf-8") as f:
        for line in f:
            m_tx = tx_re.search(line)
            if m_tx:
                t_s, nid, seq, gt = float(m_tx.group(1)), int(m_tx.group(2)), int(m_tx.group(3)), m_tx.group(4)
                tx_times[(nid, seq)] = (t_s, gt)
                continue

            m_rx = rx_re.search(line)
            if m_rx:
                t_s, nid, seq = float(m_rx.group(1)), int(m_rx.group(2)), int(m_rx.group(3))
                rx_times[(nid, seq)] = t_s
                continue

            m_fog = fog_re.search(line)
            if m_fog:
                pkt = json.loads(m_fog.group(1))
                packets.append(pkt)
                continue

            m_eng = eng_re.search(line)
            if m_eng:
                nid = int(m_eng.group(1))
                cpu, lpm, tx_t, rx_t, tot = [int(m_eng.group(i)) for i in range(2, 7)]
                if tot > 0:
                    energest_latest[nid] = {
                        "tx_duty_pct": (tx_t / tot) * 100.0,
                        "rx_duty_pct": (rx_t / tot) * 100.0,
                        "cpu_duty_pct": (cpu / tot) * 100.0,
                    }

    # Compute WSN per-packet latencies & attach ground truth ONLY for evaluation scoring
    wsn_latencies_ms: List[float] = []
    for pkt in packets:
        key = (int(pkt["node"]), int(pkt["seq"]))
        if key in tx_times:
            t_tx, gt = tx_times[key]
            pkt["_gt_label"] = gt
            if key in rx_times:
                wsn_latencies_ms.append((rx_times[key] - t_tx) * 1000.0)

    # Separate Energest TX duty cycle by architectural tier
    root_tx = [v["tx_duty_pct"] for n, v in energest_latest.items() if n == 1]
    inner_tx = [v["tx_duty_pct"] for n, v in energest_latest.items() if 2 <= n <= 6]
    outer_tx = [v["tx_duty_pct"] for n, v in energest_latest.items() if n >= 7]

    pdr = len(rx_times) / len(tx_times) if tx_times else 0.0

    return {
        "tx_count": len(tx_times),
        "rx_count": len(rx_times),
        "pdr": pdr,
        "wsn_lat_p50_ms": float(np.median(wsn_latencies_ms)) if wsn_latencies_ms else 0.0,
        "wsn_lat_p95_ms": float(np.percentile(wsn_latencies_ms, 95)) if wsn_latencies_ms else 0.0,
        "root_tx_duty_pct": float(np.mean(root_tx)) if root_tx else 0.0,
        "inner_tx_duty_pct": float(np.mean(inner_tx)) if inner_tx else 0.0,
        "outer_tx_duty_pct": float(np.mean(outer_tx)) if outer_tx else 0.0,
        "packets": packets,
    }


def evaluate_policy_on_packets(
    packets: List[Dict[str, Any]],
    mode: str,
    shared_slm: SLMEngine = None,
) -> Dict[str, Any]:
    """Runs a Fog evaluation policy (without leaking _gt_label to the evaluator)."""
    from fog_node.semantic_evaluator import SemanticEvaluator

    evaluator = SemanticEvaluator(mode=mode, slm_engine=shared_slm)
    engine = JEVDecisionEngine(evaluator_mode=mode, evaluator=evaluator)

    wall_latencies = []
    tp = fp = fn = tn = 0
    critical_total = critical_immediate = 0

    for pkt in packets:
        gt = pkt.get("_gt_label", "NORMAL")
        # Pass ONLY clean telemetry fields (zero label leakage!)
        clean_pkt = {
            "node": pkt["node"],
            "seq": pkt["seq"],
            "temp": pkt["temp"],
            "vib": pkt["vib"],
            "bat": pkt["bat"],
        }
        action, details = engine.process_telemetry(clean_pkt)
        wall_latencies.append(details["wall_latency_ms"])

        is_gt_anom = gt in ("WARNING", "CRITICAL")
        is_pred_anom = details["nu_k"] >= 0.40

        if is_gt_anom and is_pred_anom:
            tp += 1
        elif not is_gt_anom and is_pred_anom:
            fp += 1
        elif is_gt_anom and not is_pred_anom:
            fn += 1
        else:
            tn += 1

        if gt == "CRITICAL":
            critical_total += 1
            if action == "DIRECT_FORWARD":
                critical_immediate += 1

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    crit_dispatch_rate = (critical_immediate / critical_total) * 100.0 if critical_total > 0 else 100.0

    baseline_bytes = sum(
        len(
            json.dumps(
                {
                    "node": p["node"],
                    "seq": p["seq"],
                    "temp": p["temp"],
                    "vib": p["vib"],
                    "bat": p["bat"],
                    "event": "RAW_TELEMETRY",
                    "voi_score": 0.0,
                    "timestamp": 1700000000.0,
                }
            ).encode("utf-8")
        )
        for p in packets
    )
    backhaul_bytes = engine.stats["total_backhaul_bytes"]
    savings_pct = ((baseline_bytes - backhaul_bytes) / baseline_bytes) * 100.0 if baseline_bytes > 0 else 0.0

    return {
        "n_packets": len(packets),
        "baseline_bytes": baseline_bytes,
        "backhaul_bytes": backhaul_bytes,
        "savings_pct": savings_pct,
        "fog_energy_j": engine.stats["fog_energy_joules"],
        "fog_energy_j_per_100": (engine.stats["fog_energy_joules"] / max(1, len(packets))) * 100.0,
        "lat_p50_ms": float(np.median(wall_latencies)) if wall_latencies else 0.0,
        "lat_p95_ms": float(np.percentile(wall_latencies, 95)) if wall_latencies else 0.0,
        "slm_calls": engine.stats["slm_eval_invocations"] + engine.stats["slm_summary_invocations"],
        "slm_skipped": engine.stats["slm_skipped_redundant"],
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "critical_immediate_pct": crit_dispatch_rate,
    }


def generate_ablation_plots(results: Dict[str, Any], out_path: str) -> None:
    """Generates a 4-panel publication-quality figure from multi-seed results."""
    fig, axs = plt.subplots(2, 2, figsize=(13, 9))
    fig.patch.set_facecolor("#ffffff")

    # Panel 1: Backhaul Bytes (Median + IQR across seeds)
    seeds_data = results["per_seed"]
    send_all_b = [s["heuristic_jev"]["baseline_bytes"] for s in seeds_data]
    heur_b = [s["heuristic_jev"]["backhaul_bytes"] for s in seeds_data]
    hyb_b = [s["hybrid_slm"]["backhaul_bytes"] for s in seeds_data]

    labels1 = ["Send-All\n(Cloud Only)", "Heuristic + JEV\n(No SLM)", "Hybrid SLM + JEV\n(Proposed)"]
    medians1 = [np.median(send_all_b), np.median(heur_b), np.median(hyb_b)]
    err_low1 = [m - np.percentile(d, 25) for m, d in zip(medians1, [send_all_b, heur_b, hyb_b])]
    err_high1 = [np.percentile(d, 75) - m for m, d in zip(medians1, [send_all_b, heur_b, hyb_b])]

    bars1 = axs[0, 0].bar(labels1, medians1, yerr=[err_low1, err_high1], capsize=5,
                          color=["#e74c3c", "#f39c12", "#2ecc71"], width=0.52)
    axs[0, 0].set_title("Backhaul Traffic per 120s Run (Median & IQR, n=5 seeds)", fontweight="bold")
    axs[0, 0].set_ylabel("Transmitted Bytes to Cloud (B)")
    axs[0, 0].grid(axis="y", linestyle=":", alpha=0.6)
    for bar, m in zip(bars1, medians1):
        axs[0, 0].text(bar.get_x() + bar.get_width() / 2, m + max(medians1) * 0.03,
                       f"{int(m):,} B", ha="center", fontweight="bold", fontsize=9)

    # Panel 2: Fog Latency per Packet (p50 vs p95)
    always_data = results["always_slm_benchmark"]
    heur_p50 = float(np.median([s["heuristic_jev"]["lat_p50_ms"] for s in seeds_data]))
    heur_p95 = float(np.median([s["heuristic_jev"]["lat_p95_ms"] for s in seeds_data]))
    hyb_p50 = float(np.median([s["hybrid_slm"]["lat_p50_ms"] for s in seeds_data]))
    hyb_p95 = float(np.median([s["hybrid_slm"]["lat_p95_ms"] for s in seeds_data]))

    x2 = np.arange(3)
    w2 = 0.34
    p50s = [always_data["lat_p50_ms"], hyb_p50, max(0.5, heur_p50)]
    p95s = [always_data["lat_p95_ms"], hyb_p95, max(0.5, heur_p95)]
    axs[0, 1].bar(x2 - w2 / 2, p50s, width=w2, label="p50 (Median)", color="#3498db")
    axs[0, 1].bar(x2 + w2 / 2, p95s, width=w2, label="p95 (Tail)", color="#9b59b6")
    axs[0, 1].set_xticks(x2)
    axs[0, 1].set_xticklabels(["Always-SLM\n(Saturation)", "Hybrid SLM + JEV\n(Proposed)", "Heuristic + JEV\n(No SLM)"])
    axs[0, 1].set_title("Fog Processing Latency per Packet (p50 vs p95)", fontweight="bold")
    axs[0, 1].set_ylabel("Latency (ms)")
    axs[0, 1].grid(axis="y", linestyle=":", alpha=0.6)
    axs[0, 1].legend()
    for i, (v50, v95) in enumerate(zip(p50s, p95s)):
        axs[0, 1].text(i - w2 / 2, v50 + 30, f"{v50:.0f}", ha="center", fontsize=8, fontweight="bold")
        axs[0, 1].text(i + w2 / 2, v95 + 30, f"{v95:.0f}", ha="center", fontsize=8, fontweight="bold")

    # Panel 3: Fog Compute Energy per 100 Telemetry Packets (Joules)
    hyb_e100 = [s["hybrid_slm"]["fog_energy_j_per_100"] for s in seeds_data]
    heur_e100 = [s["heuristic_jev"]["fog_energy_j_per_100"] for s in seeds_data]
    e_vals = [always_data["fog_energy_j_per_100"], float(np.median(hyb_e100)), float(np.median(heur_e100))]
    bars3 = axs[1, 0].bar(
        ["Always-SLM\n(No JEV Gate)", "Hybrid SLM + JEV\n(Proposed)", "Heuristic + JEV\n(No SLM)"],
        e_vals,
        color=["#e74c3c", "#2ecc71", "#f39c12"],
        width=0.52,
    )
    axs[1, 0].set_title("Fog Compute Energy per 100 Packets (Joules)", fontweight="bold")
    axs[1, 0].set_ylabel("Estimated Energy (J)")
    axs[1, 0].grid(axis="y", linestyle=":", alpha=0.6)
    for bar, ev in zip(bars3, e_vals):
        axs[1, 0].text(bar.get_x() + bar.get_width() / 2, ev + max(e_vals) * 0.03,
                       f"{ev:.1f} J", ha="center", fontweight="bold", fontsize=9)

    # Panel 4: WSN Multi-Hop Energest TX Duty Cycle by Architectural Tier
    wsn_root = [s["wsn"]["root_tx_duty_pct"] for s in seeds_data]
    wsn_inner = [s["wsn"]["inner_tx_duty_pct"] for s in seeds_data]
    wsn_outer = [s["wsn"]["outer_tx_duty_pct"] for s in seeds_data]
    tier_meds = [np.median(wsn_outer), np.median(wsn_inner), np.median(wsn_root)]
    tier_err_lo = [m - np.percentile(d, 25) for m, d in zip(tier_meds, [wsn_outer, wsn_inner, wsn_root])]
    tier_err_hi = [np.percentile(d, 75) - m for m, d in zip(tier_meds, [wsn_outer, wsn_inner, wsn_root])]

    bars4 = axs[1, 1].bar(
        ["Outer Tier\n(2-Hop Leaves, n=10)", "Inner Tier\n(1-Hop Relays, n=5)", "DODAG Root\n(CoAP Sink, n=1)"],
        tier_meds,
        yerr=[tier_err_lo, tier_err_hi],
        capsize=5,
        color=["#1abc9c", "#3498db", "#34495e"],
        width=0.52,
    )
    axs[1, 1].set_title("WSN CoAP Radio TX Duty Cycle by Topology Tier (Energest)", fontweight="bold")
    axs[1, 1].set_ylabel("TX Duty Cycle (%)")
    axs[1, 1].grid(axis="y", linestyle=":", alpha=0.6)
    for bar, tv in zip(bars4, tier_meds):
        axs[1, 1].text(bar.get_x() + bar.get_width() / 2, tv + max(tier_meds) * 0.03,
                       f"{tv:.3f}%", ha="center", fontweight="bold", fontsize=9)

    plt.tight_layout()
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    plt.savefig(out_path, dpi=300)
    print(f"\n📊 Multi-seed ablation figure saved to: {out_path}")


def main():
    parser = argparse.ArgumentParser(description="Multi-Seed WSN + Real SLM-JEV Ablation Suite")
    parser.add_argument("--seeds", type=int, nargs="+", default=[101, 202, 303, 404, 505])
    parser.add_argument("--always-slm-packets", type=int, default=50,
                        help="Number of packets from seed 101 to benchmark Always-SLM saturation")
    parser.add_argument("--reuse-logs", action="store_true", help="Reuse existing seed_*.testlog files if present")
    args = parser.parse_args()

    print("==================================================================")
    print(" 🧪 MULTI-SEED COOJA + REAL SLM-JEV ABLATION EVALUATION")
    print("==================================================================")

    # Pre-load real SLM once across all runs
    shared_slm = SLMEngine()
    print("🧠 Loading Qwen2.5-0.5B-Instruct (Q4_K_M)...")
    shared_slm.load()
    print(f"   Loaded in {shared_slm.load_time_s:.2f}s | RSS = {shared_slm.get_ram_mb():.1f} MB\n")

    per_seed_results = []

    for idx, seed in enumerate(args.seeds):
        log_path = os.path.join(LOGS_DIR, f"seed_{seed}.testlog")
        if args.reuse_logs and os.path.exists(log_path):
            print(f"[Seed {seed}] Reusing {log_path}")
        else:
            print(f"[Seed {seed}] Running 16-mote CoAP Cooja simulation...")
            log_path = run_cooja_seed(seed, skip_compile=(idx > 0))

        wsn_data = parse_cooja_log(log_path)
        packets = wsn_data.pop("packets")
        print(
            f"   WSN: TX={wsn_data['tx_count']}, RX={wsn_data['rx_count']}, "
            f"PDR={wsn_data['pdr']:.4f}, WSN Lat p50={wsn_data['wsn_lat_p50_ms']:.1f}ms / p95={wsn_data['wsn_lat_p95_ms']:.1f}ms"
        )

        heur_res = evaluate_policy_on_packets(packets, mode="heuristic")
        hyb_res = evaluate_policy_on_packets(packets, mode="hybrid_slm", shared_slm=shared_slm)
        print(
            f"   Hybrid SLM+JEV: Savings={hyb_res['savings_pct']:.2f}% | "
            f"SLM calls={hyb_res['slm_calls']} (skipped {hyb_res['slm_skipped']}) | "
            f"Energy={hyb_res['fog_energy_j']:.1f}J | F1={hyb_res['f1']:.3f} | "
            f"Critical Direct={hyb_res['critical_immediate_pct']:.1f}%"
        )

        per_seed_results.append(
            {
                "seed": seed,
                "wsn": wsn_data,
                "heuristic_jev": heur_res,
                "hybrid_slm": hyb_res,
            }
        )

    # Benchmark Always-SLM saturation on slice of Seed 101
    first_log = os.path.join(LOGS_DIR, f"seed_{args.seeds[0]}.testlog")
    first_pkts = parse_cooja_log(first_log)["packets"][: args.always_slm_packets]
    print(f"\n[Saturation Benchmark] Running Always-SLM on {len(first_pkts)} packets of Seed {args.seeds[0]}...")
    always_slm_res = evaluate_policy_on_packets(first_pkts, mode="always_slm", shared_slm=shared_slm)
    print(
        f"   Always-SLM: p50={always_slm_res['lat_p50_ms']:.1f}ms, p95={always_slm_res['lat_p95_ms']:.1f}ms, "
        f"Energy/100pkts={always_slm_res['fog_energy_j_per_100']:.1f}J, F1={always_slm_res['f1']:.3f}"
    )

    # Aggregate 5-seed statistics
    pdrs = [s["wsn"]["pdr"] for s in per_seed_results]
    hyb_savings = [s["hybrid_slm"]["savings_pct"] for s in per_seed_results]
    hyb_f1 = [s["hybrid_slm"]["f1"] for s in per_seed_results]
    hyb_e100 = [s["hybrid_slm"]["fog_energy_j_per_100"] for s in per_seed_results]
    hyb_p50 = [s["hybrid_slm"]["lat_p50_ms"] for s in per_seed_results]
    hyb_p95 = [s["hybrid_slm"]["lat_p95_ms"] for s in per_seed_results]
    crit_rates = [s["hybrid_slm"]["critical_immediate_pct"] for s in per_seed_results]

    summary = {
        "n_seeds": len(args.seeds),
        "wsn_pdr_median_ci": bootstrap_ci(pdrs),
        "hybrid_savings_pct_median_ci": bootstrap_ci(hyb_savings),
        "hybrid_f1_median_ci": bootstrap_ci(hyb_f1),
        "hybrid_critical_dispatch_median_ci": bootstrap_ci(crit_rates),
        "hybrid_energy_per_100_median_ci": bootstrap_ci(hyb_e100),
        "hybrid_lat_p50_median": float(np.median(hyb_p50)),
        "hybrid_lat_p95_median": float(np.median(hyb_p95)),
        "always_slm_energy_per_100": always_slm_res["fog_energy_j_per_100"],
        "always_slm_lat_p50_ms": always_slm_res["lat_p50_ms"],
        "always_slm_lat_p95_ms": always_slm_res["lat_p95_ms"],
        "fog_energy_reduction_vs_always_slm_pct": (
            (always_slm_res["fog_energy_j_per_100"] - float(np.median(hyb_e100)))
            / always_slm_res["fog_energy_j_per_100"]
            * 100.0
        ),
    }

    output_bundle = {
        "summary": summary,
        "per_seed": per_seed_results,
        "always_slm_benchmark": always_slm_res,
    }

    json_out = os.path.join(ROOT_DIR, "experiments", "ablation_results.json")
    with open(json_out, "w", encoding="utf-8") as f:
        json.dump(output_bundle, f, indent=2)

    plot_out = os.path.join(ROOT_DIR, "experiments", "ablation_comparison.png")
    generate_ablation_plots(output_bundle, plot_out)

    print("\n==================================================================")
    print(" 📈 SUMMARY STATISTICS (5 SEEDS, 95% BOOTSTRAP CI)")
    print("==================================================================")
    print(f"WSN CoAP PDR              : {summary['wsn_pdr_median_ci'][0]:.4f} "
          f"(CI: {summary['wsn_pdr_median_ci'][1]:.4f}–{summary['wsn_pdr_median_ci'][2]:.4f})")
    print(f"Backhaul Savings (vs All) : {summary['hybrid_savings_pct_median_ci'][0]:.2f}% "
          f"(CI: {summary['hybrid_savings_pct_median_ci'][1]:.2f}–{summary['hybrid_savings_pct_median_ci'][2]:.2f}%)")
    print(f"Anomaly Detection F1      : {summary['hybrid_f1_median_ci'][0]:.3f} "
          f"(CI: {summary['hybrid_f1_median_ci'][1]:.3f}–{summary['hybrid_f1_median_ci'][2]:.3f})")
    print(f"Critical Direct Dispatch  : {summary['hybrid_critical_dispatch_median_ci'][0]:.1f}%")
    print(f"Fog Energy / 100 pkts     : {summary['hybrid_energy_per_100_median_ci'][0]:.1f} J "
          f"vs Always-SLM {summary['always_slm_energy_per_100']:.1f} J "
          f"(-{summary['fog_energy_reduction_vs_always_slm_pct']:.1f}%)")
    print(f"Fog Latency p50 / p95     : {summary['hybrid_lat_p50_median']:.1f} / {summary['hybrid_lat_p95_median']:.1f} ms "
          f"vs Always-SLM {summary['always_slm_lat_p50_ms']:.1f} / {summary['always_slm_lat_p95_ms']:.1f} ms")
    print(f"Saved JSON results to     : {json_out}")
    print("==================================================================")


if __name__ == "__main__":
    main()
