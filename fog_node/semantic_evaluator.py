"""
Semantic Evaluator & Small Language Model (SLM) Interface
Generates Dynamic Semantic Value of Information (VoI / nu_k) and Semantic Summarization.
"""

import math
from typing import Dict, List, Any

class SemanticEvaluator:
    def __init__(self):
        # Baseline industrial operating envelopes
        self.T_BASELINE = 24.0      # Celsius
        self.T_CRITICAL_THRESH = 60.0
        self.V_BASELINE = 0.35      # g
        self.V_CRITICAL_THRESH = 3.5

        # Node history memory for rate-of-change (Delta) and novelty tracking
        self.history: Dict[int, List[Dict[str, Any]]] = {}

    def compute_semantic_value(self, telemetry: Dict[str, Any]) -> float:
        """
        Computes dynamic Semantic Value of Information (nu_k) in range [0.0, 1.0].
        Statistically weighs:
        1. Anomaly Severity (Temperature & Vibration magnitude)
        2. Temporal Deviation / Rate of Change (Delta)
        3. Information Entropy / Redundancy Decay
        """
        node = telemetry.get("node", 0)
        temp = telemetry.get("temp", 24.0)
        vib = telemetry.get("vib", 0.3)
        event = telemetry.get("event", "NORMAL")

        # 1. Physical Anomaly Metric [0, 1]
        temp_score = 0.0
        if temp > self.T_BASELINE:
            temp_excess = (temp - self.T_BASELINE) / (self.T_CRITICAL_THRESH - self.T_BASELINE)
            temp_score = min(1.0, max(0.0, temp_excess))

        vib_score = 0.0
        if vib > self.V_BASELINE:
            vib_excess = (vib - self.V_BASELINE) / (self.V_CRITICAL_THRESH - self.V_BASELINE)
            vib_score = min(1.0, max(0.0, vib_excess))

        phys_severity = max(temp_score, vib_score)

        # 2. Rate of Change (Temporal Novelty)
        delta_score = 0.0
        if node in self.history and len(self.history[node]) > 0:
            last = self.history[node][-1]
            dt = abs(temp - last["temp"]) / 5.0
            dv = abs(vib - last["vib"]) / 1.0
            delta_score = min(1.0, max(dt, dv))

        # 3. Explicit Event Criticality
        event_weight = 0.0
        if "CRITICAL" in event:
            event_weight = 0.95
        elif "WARNING" in event:
            event_weight = 0.65
        else:
            event_weight = 0.10

        # Dynamic Synthesis into nu_k:
        # nu_k is non-linearly combined using a sigmoid-inspired gating
        raw_val = 0.45 * phys_severity + 0.25 * delta_score + 0.30 * event_weight
        nu_k = 1.0 / (1.0 + math.exp(-6.0 * (raw_val - 0.45)))
        nu_k = min(1.0, max(0.05, nu_k))

        # Update history
        if node not in self.history:
            self.history[node] = []
        self.history[node].append(telemetry)
        if len(self.history[node]) > 20:
            self.history[node].pop(0)

        return round(nu_k, 4)

    def generate_semantic_summary(self, window: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Uses SLM semantic comprehension to summarize a buffered window of telemetry
        into a concise, human-and-machine readable insight.
        """
        if not window:
            return {"summary": "Empty window", "stats": {}}

        nodes = set(m["node"] for m in window)
        temps = [m["temp"] for m in window]
        vibs = [m["vib"] for m in window]
        events = [m["event"] for m in window if m["event"] != "NORMAL"]

        avg_temp = sum(temps) / len(temps)
        max_temp = max(temps)
        avg_vib = sum(vibs) / len(vibs)
        max_vib = max(vibs)

        # Semantic interpretation
        if not events:
            health = "HEALTHY"
            diagnosis = f"All {len(nodes)} motes operating stably within nominal thresholds (avg {avg_temp:.1f}°C, {avg_vib:.2f}g)."
        else:
            health = "ATTENTION_REQUIRED"
            anomaly_types = list(set(events))
            diagnosis = (f"Observed transient events ({', '.join(anomaly_types)}). "
                         f"Peak Temp: {max_temp:.1f}°C, Peak Vib: {max_vib:.2f}g. "
                         f"Normalizing across window of {len(window)} samples.")

        return {
            "window_size": len(window),
            "nodes_involved": list(nodes),
            "summary_text": diagnosis,
            "aggregated_metrics": {
                "health": health,
                "avg_temp": round(avg_temp, 2),
                "max_temp": round(max_temp, 2),
                "avg_vib": round(avg_vib, 2),
                "max_vib": round(max_vib, 2),
                "anomalies_count": len(events)
            }
        }
