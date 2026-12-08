"""
Fog Node Agent Runner
Listens for WSN telemetry from the Gateway / Cooja (batch file, live --follow tail, or stdin),
evaluates Semantic Value of Information (VoI) with the SLM, and executes JEV decisions.
"""

import argparse
import json
import os
import re
import sys
import time
from typing import Iterator, Optional

# Ensure workspace root is in python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fog_node.jev_decision_engine import JEVDecisionEngine


def _follow_file(filepath: str, poll_interval: float = 0.25) -> Iterator[str]:
    """Yields lines from a growing log file in real time (handles log truncation on restart)."""
    while not os.path.exists(filepath):
        time.sleep(poll_interval)

    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        while True:
            line = f.readline()
            if line:
                yield line
            else:
                # Detect if Cooja truncated COOJA.testlog for a new simulation run
                if os.path.exists(filepath) and os.path.getsize(filepath) < f.tell():
                    f.seek(0)
                time.sleep(poll_interval)


def run_fog_agent(
    input_file_path: Optional[str] = None,
    mode: str = "hybrid_slm",
    follow: bool = False,
) -> None:
    print("==========================================================")
    print(f" 🚀 FOG NODE AGENT STARTED (mode={mode}, follow={follow})")
    print("==========================================================")

    engine = JEVDecisionEngine(evaluator_mode=mode)
    # Pre-load SLM up front in follow mode so first live alert has zero model-load delay
    if follow and engine.evaluator.slm is not None:
        engine.evaluator.slm.load()
        print(f"🧠 SLM Loaded in {engine.evaluator.slm.load_time_s:.2f}s "
              f"(RSS: {engine.evaluator.slm.get_ram_mb():.1f} MB). Listening for telemetry...\n")

    pattern = re.compile(r"\[FOG_INPUT\]\s*(\{.*\})")

    if input_file_path and follow:
        lines_stream = _follow_file(input_file_path)
    elif input_file_path:
        with open(input_file_path, "r", encoding="utf-8") as f:
            lines_stream = f.readlines()
    else:
        lines_stream = sys.stdin

    try:
        for line in lines_stream:
            line = line.strip()
            match = pattern.search(line)
            if not match:
                continue

            try:
                data = json.loads(match.group(1))
                action, details = engine.process_telemetry(data)

                slm_tag = "SLM" if details["used_slm_eval"] else "GATE"
                buf_info = (
                    details.get("status")
                    or details.get("summary")
                    or f"buffer: {details.get('buffered_count', 0)}"
                )
                print(
                    f"📡 Node {data['node']:>2} | Temp:{data['temp']:>5.1f}°C | Vib:{data['vib']:>4.2f}g | "
                    f"VoI:{details['nu_k']:>4.2f} ({slm_tag:<4}) ➔ [{action:<14}] "
                    f"({details['wall_latency_ms']:>6.1f} ms) | {buf_info}",
                    flush=True,
                )
            except Exception as e:
                print(f"Error parsing line: {line} -> {e}")
    except KeyboardInterrupt:
        print("\n🛑 Stopping Fog Node Agent...")

    print("\n==========================================================")
    print(" 📊 FOG NODE FINAL METRICS & SAVINGS SUMMARY")
    print("==========================================================")
    s = engine.stats
    print(f"Evaluator Mode             : {mode}")
    print(f"Total Telemetry Received   : {s['total_processed']}")
    print(f"  • Caching Actions        : {s['actions_caching']}")
    print(f"  • Summarization Actions  : {s['actions_summarization']}")
    print(f"  • Direct Urgent Dispatches: {s['actions_direct_forward']}")
    print(f"SLM Eval Invocations       : {s['slm_eval_invocations']} (skipped redundant: {s['slm_skipped_redundant']})")
    print(f"SLM Summary Invocations    : {s['slm_summary_invocations']}")
    print(f"Total Fog Wall Latency     : {s['fog_wall_latency_ms']:.1f} ms")
    print(f"Total Fog CPU Time         : {s['fog_cpu_time_ms']:.1f} ms")
    print(f"Estimated Fog Energy       : {s['fog_energy_joules']:.3f} J")
    if engine.evaluator.slm is not None:
        print(f"Process RAM Footprint (RSS): {engine.evaluator.slm.get_ram_mb():.1f} MB")
    print(f"Total Backhaul Bytes       : {s['total_backhaul_bytes']} B")

    baseline_bytes = s["total_processed"] * 168
    savings_pct = (
        ((baseline_bytes - s["total_backhaul_bytes"]) / baseline_bytes) * 100
        if baseline_bytes > 0
        else 0.0
    )
    print(f"Baseline Backhaul Bytes    : {baseline_bytes} B")
    print(f"Traffic Reduction Savings  : {savings_pct:.2f}%")
    print("==========================================================")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Fog Node Agent (SLM + JEV)")
    parser.add_argument("input_file", nargs="?", default=None, help="Optional Cooja log file path")
    parser.add_argument(
        "--mode",
        choices=["hybrid_slm", "always_slm", "heuristic"],
        default="hybrid_slm",
        help="Evaluation mode (default: hybrid_slm)",
    )
    parser.add_argument(
        "-f", "--follow",
        action="store_true",
        help="Tail the log file in real time while Cooja is running",
    )
    args = parser.parse_args()
    run_fog_agent(args.input_file, mode=args.mode, follow=args.follow)
