"""
Comprehensive Experiment & Evaluation Suite
Runs comparison between Baseline (Direct Forwarding) and Proposed SLM-JEV Framework.
Generates metrics and visualization plots for the Technical Report.
"""

import os
import sys
import re
import json
import time

# Ensure workspace root is in python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import matplotlib.pyplot as plt
import numpy as np
from fog_node.jev_decision_engine import JEVDecisionEngine

def run_evaluation(log_file: str, output_plot: str = "experiments/results_comparison.png"):
    print("==========================================================")
    print(" 🧪 RUNNING EXPERIMENTAL EVALUATION: BASELINE vs JEV")
    print("==========================================================")

    pattern = re.compile(r"\[FOG_INPUT\]\s*(\{.*\})")
    telemetry_data = []

    with open(log_file, "r", encoding="utf-8") as f:
        for line in f:
            m = pattern.search(line)
            if m:
                telemetry_data.append(json.loads(m.group(1)))

    if not telemetry_data:
        print("No telemetry data found in log file!")
        return

    # 1. Baseline Evaluation (Naive: Send Every Packet to Cloud)
    baseline_bytes_cum = []
    current_b = 0
    for t in telemetry_data:
        current_b += 168 # bytes per raw HTTP telemetry request
        baseline_bytes_cum.append(current_b)

    # 2. Proposed Framework (SLM + JEV)
    engine = JEVDecisionEngine()
    jev_bytes_cum = []
    actions_taken = []
    voi_scores = []
    current_j = 0

    for t in telemetry_data:
        action, details = engine.process_telemetry(t)
        actions_taken.append(action)
        voi_scores.append(details["nu_k"])
        current_j += details.get("bytes_sent", 0)
        jev_bytes_cum.append(current_j)

    total_samples = len(telemetry_data)
    total_baseline_b = baseline_bytes_cum[-1]
    total_jev_b = jev_bytes_cum[-1]
    traffic_savings = ((total_baseline_b - total_jev_b) / total_baseline_b) * 100

    print(f"Total Telemetry Samples: {total_samples}")
    print(f"Baseline Backhaul Traffic: {total_baseline_b} Bytes")
    print(f"Proposed JEV Backhaul   : {total_jev_b} Bytes")
    print(f"Backhaul Bandwidth Saved: {traffic_savings:.2f}%")

    # 3. Generate Evaluation Graphs for the Student's Report
    fig, axs = plt.subplots(1, 3, figsize=(16, 4.5))
    fig.patch.set_facecolor('#ffffff')

    # Subplot 1: Cumulative Backhaul Bytes
    x = range(1, total_samples + 1)
    axs[0].plot(x, baseline_bytes_cum, label="Baseline (Send All)", color="#e74c3c", linewidth=2.5, linestyle="--")
    axs[0].plot(x, jev_bytes_cum, label="Proposed JEV + SLM", color="#2ecc71", linewidth=2.5)
    axs[0].set_title("Cumulative Backhaul Traffic (Bytes)", fontsize=12, fontweight="bold")
    axs[0].set_xlabel("Packet Sequence Index", fontsize=10)
    axs[0].set_ylabel("Bytes Transmitted", fontsize=10)
    axs[0].grid(True, linestyle=":", alpha=0.6)
    axs[0].legend()

    # Subplot 2: Dynamic VoI (Semantic Value of Information)
    colors = {"CACHE": "#3498db", "SUMMARIZE": "#f39c12", "DIRECT_FORWARD": "#e74c3c"}
    point_colors = [colors[a] for a in actions_taken]
    axs[1].scatter(x, voi_scores, c=point_colors, s=55, zorder=3)
    axs[1].axhline(0.75, color='#e74c3c', linestyle=':', label="Urgent Threshold (0.75)")
    axs[1].axhline(0.40, color='#f39c12', linestyle=':', label="Summary Threshold (0.40)")
    axs[1].set_title("Dynamic Semantic Value (VoI - $\\nu_k$)", fontsize=12, fontweight="bold")
    axs[1].set_xlabel("Packet Sequence Index", fontsize=10)
    axs[1].set_ylabel("Semantic Value $\\nu_k$", fontsize=10)
    axs[1].set_ylim(-0.05, 1.05)
    axs[1].grid(True, linestyle=":", alpha=0.6)
    axs[1].legend(loc="lower right")

    # Subplot 3: Action Distribution Breakdown
    action_counts = {
        "Caching": actions_taken.count("CACHE"),
        "Summarize": actions_taken.count("SUMMARIZE"),
        "Direct Send": actions_taken.count("DIRECT_FORWARD")
    }
    bars = axs[2].bar(action_counts.keys(), action_counts.values(), color=["#3498db", "#f39c12", "#e74c3c"], width=0.55)
    axs[2].set_title("JEV Action Distribution", fontsize=12, fontweight="bold")
    axs[2].set_ylabel("Number of Decisions", fontsize=10)
    axs[2].grid(axis="y", linestyle=":", alpha=0.6)
    for bar in bars:
        yval = bar.get_height()
        axs[2].text(bar.get_x() + bar.get_width()/2.0, yval + 0.1, int(yval), ha='center', va='bottom', fontweight='bold')

    plt.tight_layout()
    os.makedirs(os.path.dirname(output_plot), exist_ok=True)
    plt.savefig(output_plot, dpi=300)
    print(f"📊 Graphs saved successfully to: {output_plot}")

if __name__ == "__main__":
    run_evaluation("contiki-ng/tools/cooja/COOJA.testlog")
