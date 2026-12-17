"""
Fog Node Agent Runner
Listens for WSN telemetry from the Gateway / Cooja (batch file, live --follow tail, or stdin),
evaluates Semantic Value of Information (VoI) with the SLM, and executes JEV decisions.
"""

import argparse
import json
import os
import queue
import re
import sys
import threading
import time
from typing import Any, Dict, Iterator, Optional

import requests

# Ensure workspace root is in python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fog_node.jev_decision_engine import JEVDecisionEngine


def _start_studio_mirror_worker(cloud_url: str) -> "queue.Queue[Optional[Dict[str, Any]]]":
    """Streams live Fog JEV decisions asynchronously to the 3D Studio without adding latency."""
    q: "queue.Queue[Optional[Dict[str, Any]]]" = queue.Queue(maxsize=512)

    def _worker() -> None:
        session = requests.Session()
        endpoint = f"{cloud_url.rstrip('/')}/api/studio/event"
        while True:
            item = q.get()
            if item is None:
                break
            try:
                session.post(endpoint, json=item, timeout=0.35)
            except Exception:
                pass
            finally:
                q.task_done()

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return q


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
    cache_limit: int = 16,
) -> None:
    print("==========================================================")
    print(f" 🚀 FOG NODE AGENT STARTED (mode={mode}, cache_limit={cache_limit}, follow={follow})")
    print("==========================================================")

    engine = JEVDecisionEngine(evaluator_mode=mode, cache_limit=cache_limit)
    studio_q = _start_studio_mirror_worker(engine.cloud_url)

    # Background live parametric sync worker (polls /api/fog/config so Studio sliders tune Fog Agent live)
    def _config_sync_worker() -> None:
        session = requests.Session()
        endpoint = f"{engine.cloud_url.rstrip('/')}/api/fog/config"
        last_ver = -1
        while True:
            try:
                r = session.get(endpoint, timeout=0.4)
                if r.ok:
                    cfg = r.json()
                    ver = int(cfg.get("version", 0))
                    if last_ver != -1 and ver != last_ver:
                        engine.w_v = float(cfg.get("w_v", engine.w_v))
                        engine.w_e = float(cfg.get("w_e", engine.w_e))
                        engine.w_t = float(cfg.get("w_t", engine.w_t))
                        engine.cache_limit = max(4, int(cfg.get("cache_limit", engine.cache_limit)))
                        engine.fog_pressure_override = cfg.get("fog_pressure_override")
                        engine.evaluator.novelty_threshold = float(cfg.get("novelty_threshold", engine.evaluator.novelty_threshold))
                        pol = str(cfg.get("policy", ""))
                        if pol in ("hybrid_slm", "always_slm", "heuristic", "heuristic_jev"):
                            new_mode = "heuristic" if pol.startswith("heuristic") else pol
                            if new_mode in ("hybrid_slm", "always_slm") and engine.evaluator.slm is None:
                                from fog_node.slm_engine import SLMEngine
                                engine.evaluator.slm = SLMEngine()
                            engine.evaluator.mode = new_mode
                        print(
                            f"⚙ [LIVE PARAMETRIC UPDATE] policy={engine.evaluator.mode}, tau={engine.evaluator.novelty_threshold:.2f}, "
                            f"w=({engine.w_v:.2f},{engine.w_e:.2f},{engine.w_t:.2f}), K={engine.cache_limit}",
                            flush=True,
                        )
                    last_ver = ver
            except Exception:
                pass
            time.sleep(0.8)

    threading.Thread(target=_config_sync_worker, daemon=True).start()
    # Pre-load SLM up front in follow mode so first live alert has zero model-load delay
    if follow and engine.evaluator.slm is not None:
        engine.evaluator.slm.load()
        print(f"🧠 SLM Loaded in {engine.evaluator.slm.load_time_s:.2f}s "
              f"(RSS: {engine.evaluator.slm.get_ram_mb():.1f} MB). Listening for telemetry...\n")

    pattern = re.compile(r"\[FOG_INPUT\]\s*(\{.*\})")
    bat_pattern = re.compile(r"\[FOG_BATTERY\]\s*(\{.*\})")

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
            bat_match = bat_pattern.search(line)
            if bat_match:
                try:
                    bdata = json.loads(bat_match.group(1))
                    print(
                        f"🔋 Node {bdata['node']:>2} | Bat:{bdata['bat']:>3}% ({bdata.get('mv', 3300)} mV) | "
                        f"TX Duty:{bdata.get('tx_duty_pct', 0.0):>5.2f}% | Status: {bdata.get('status', 'OK')}",
                        flush=True,
                    )
                    try:
                        requests.post(
                            f"{engine.cloud_url}/api/telemetry/battery",
                            json={**bdata, "timestamp": time.time()},
                            timeout=0.35,
                        )
                    except Exception:
                        pass
                except Exception as e:
                    print(f"Error parsing battery line: {line} -> {e}")
                continue

            match = pattern.search(line)
            if not match:
                continue

            try:
                data = json.loads(match.group(1))
                action, details = engine.process_telemetry(data)

                try:
                    studio_q.put_nowait({
                        "node": int(data["node"]),
                        "seq": int(data.get("seq", 0)),
                        "temp": float(data["temp"]),
                        "vib": float(data["vib"]),
                        "bat": int(data.get("bat", 100)),
                        "nu_k": float(details["nu_k"]),
                        "action": action,
                        "utilities": details.get("utilities", {}),
                        "used_slm_eval": bool(details.get("used_slm_eval", False)),
                        "category": str(details.get("category", "ROUTINE")),
                        "diagnosis": str(details.get("diagnosis", "")),
                        "wall_latency_ms": float(details.get("wall_latency_ms", 0.0)),
                        "bytes_sent": int(details.get("bytes_sent", 0)),
                        "buffered_count": int(details.get("buffered_count", len(engine.cache_buffer))),
                        "summary": details.get("summary"),
                        "fog_stats": dict(engine.stats),
                    })
                except queue.Full:
                    pass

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
    finally:
        try:
            studio_q.put_nowait(None)
        except Exception:
            pass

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
    parser.add_argument(
        "--cache-limit",
        type=int,
        default=16,
        help="Fog local cache window capacity K before batch summarization (default: 16)",
    )
    args = parser.parse_args()
    run_fog_agent(args.input_file, mode=args.mode, follow=args.follow, cache_limit=args.cache_limit)
