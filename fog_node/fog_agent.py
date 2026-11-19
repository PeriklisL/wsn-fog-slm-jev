"""
Fog Node Agent Runner
Listens for WSN telemetry from the Gateway / Cooja, evaluates VoI, and executes JEV decisions.
"""

import os
import sys
import json
import re
from typing import Optional

# Ensure workspace root is in python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fog_node.jev_decision_engine import JEVDecisionEngine

def run_fog_agent(input_file_path: Optional[str] = None):
    print("==========================================================")
    print(" 🚀 FOG NODE AGENT STARTED (SLM + JEV Decision Framework)")
    print("==========================================================")
    
    engine = JEVDecisionEngine()
    pattern = re.compile(r"\[FOG_INPUT\]\s*(\{.*\})")

    lines_stream = []
    if input_file_path:
        with open(input_file_path, "r", encoding="utf-8") as f:
            lines_stream = f.readlines()
    else:
        lines_stream = sys.stdin

    for line in lines_stream:
        line = line.strip()
        match = pattern.search(line)
        if match:
            json_str = match.group(1)
            try:
                data = json.loads(json_str)
                action, details = engine.process_telemetry(data)
                
                buf_info = details.get('status') or details.get('summary') or f"buffer: {details.get('buffered_count', 0)}"
                print(f"📡 Node {data['node']:>2} | {data['event']:<18} | "
                      f"Temp: {data['temp']:>5.1f}°C | Vib: {data['vib']:>4.2f}g | "
                      f"VoI (ν_k): {details['nu_k']:>4.2f} ➔ [{action:<14}] ({buf_info})")
            except Exception as e:
                print(f"Error parsing line: {line} -> {e}")

    print("\n==========================================================")
    print(" 📊 FOG NODE FINAL METRICS & SAVINGS SUMMARY")
    print("==========================================================")
    s = engine.stats
    print(f"Total Telemetry Received : {s['total_processed']}")
    print(f"  • Caching Actions       : {s['actions_caching']}")
    print(f"  • Summarization Actions : {s['actions_summarization']}")
    print(f"  • Direct Urgent Dispatches: {s['actions_direct_forward']}")
    print(f"Total Backhaul Bytes      : {s['total_backhaul_bytes']} B")
    
    # Baseline comparison (if each raw packet was transmitted directly ~168 bytes)
    baseline_bytes = s['total_processed'] * 168
    savings_pct = ((baseline_bytes - s['total_backhaul_bytes']) / baseline_bytes) * 100 if baseline_bytes > 0 else 0
    print(f"Baseline Backhaul Bytes   : {baseline_bytes} B")
    print(f"Traffic Reduction Savings : {savings_pct:.2f}% 🎉")
    print("==========================================================")

if __name__ == "__main__":
    filepath = sys.argv[1] if len(sys.argv) > 1 else None
    run_fog_agent(filepath)
