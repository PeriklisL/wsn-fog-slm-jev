"""
Semantic Evaluator & Hybrid SLM Interface
Generates Dynamic Semantic Value of Information (VoI / nu_k) and Semantic Summarization
without relying on ground-truth labels from sensors.
"""

import math
from typing import Any, Dict, List, Optional

from fog_node.slm_engine import SLMEngine


class SemanticEvaluator:
    """
    Combines lightweight statistical pre-screening with a real quantized SLM
    to avoid indiscriminate SLM saturation on the Fog Node.
    """

    def __init__(
        self,
        mode: str = "hybrid_slm",
        slm_engine: Optional[SLMEngine] = None,
        novelty_threshold: float = 0.25,
    ):
        if mode not in ("hybrid_slm", "always_slm", "heuristic"):
            raise ValueError(f"Unsupported evaluator mode: {mode}")

        self.mode = mode
        self.novelty_threshold = novelty_threshold
        self.slm = slm_engine if slm_engine is not None else (
            SLMEngine() if mode in ("hybrid_slm", "always_slm") else None
        )

        # Baseline industrial operating envelopes (no ground-truth label usage)
        self.T_BASELINE = 22.5
        self.T_CRITICAL_THRESH = 84.0
        self.V_BASELINE = 0.18
        self.V_CRITICAL_THRESH = 6.5

        # Per-node sliding history for rate-of-change (Delta) and redundancy tracking
        self.history: Dict[int, List[Dict[str, Any]]] = {}

    def _compute_statistical_features(self, telemetry: Dict[str, Any]) -> Dict[str, Any]:
        """Extracts physical severity, temporal delta, and verbalized descriptors."""
        node = int(telemetry.get("node", 0))
        temp = float(telemetry.get("temp", 24.0))
        vib = float(telemetry.get("vib", 0.3))
        bat = int(telemetry.get("bat", 100))

        # 1. Physical Envelope Deviation [0, 1]
        temp_score = 0.0
        if temp > self.T_BASELINE:
            temp_score = min(1.0, (temp - self.T_BASELINE) / (self.T_CRITICAL_THRESH - self.T_BASELINE))

        vib_score = 0.0
        if vib > self.V_BASELINE:
            vib_score = min(1.0, (vib - self.V_BASELINE) / (self.V_CRITICAL_THRESH - self.V_BASELINE))

        phys_severity = max(temp_score, vib_score)

        # 2. Temporal Rate-of-Change (Delta)
        # Distinguish worsening excursions from recovery back to nominal operating envelope
        delta_score = 0.0
        dt = 0.0
        dv = 0.0
        in_nominal = (temp <= 32.0 and vib <= 1.0)
        if node in self.history and self.history[node]:
            last = self.history[node][-1]
            dt = temp - float(last["temp"])
            dv = vib - float(last["vib"])
            if in_nominal:
                delta_score = min(0.38, max(abs(dt) / 22.0, abs(dv) / 1.4))
            else:
                delta_score = min(1.0, max(abs(dt) / 26.0, abs(dv) / 2.4))

        novelty_score = min(1.0, 0.65 * phys_severity + 0.35 * delta_score)

        # Verbalize physical context for the SLM (semantic grounding)
        if temp >= 70.0:
            t_desc = "extreme overheat"
        elif temp >= 42.0:
            t_desc = "moderately elevated"
        elif temp >= 32.0:
            t_desc = "slightly warm"
        else:
            t_desc = "normal"

        if vib >= 4.5:
            v_desc = "severe shock"
        elif vib >= 1.5:
            v_desc = "elevated"
        else:
            v_desc = "stable"

        if in_nominal and (abs(dt) >= 10.0 or abs(dv) >= 1.5):
            d_desc = "recovered to nominal"
        elif abs(dt) >= 20.0 or abs(dv) >= 3.0:
            d_desc = "sudden spike"
        elif abs(dt) >= 5.0 or abs(dv) >= 0.6:
            d_desc = "gradual"
        else:
            d_desc = "low"

        context_text = (
            f"Node {node}: temp={temp:.1f}C ({t_desc}), vib={vib:.2f}g ({v_desc}), "
            f"bat={bat}%, delta={d_desc}."
        )

        return {
            "phys_severity": phys_severity,
            "delta_score": delta_score,
            "novelty_score": novelty_score,
            "context_text": context_text,
        }

    def compute_semantic_value(self, telemetry: Dict[str, Any]) -> Dict[str, Any]:
        """
        Computes dynamic Semantic Value of Information (nu_k) in [0.0, 1.0]
        along with profiling metrics (SLM invoked vs skipped, latency, CPU, energy).
        NOTE: Ground-truth 'event' field is intentionally ignored.
        """
        node = int(telemetry.get("node", 0))
        feats = self._compute_statistical_features(telemetry)

        invoke_slm = (
            self.mode == "always_slm"
            or (self.mode == "hybrid_slm" and feats["novelty_score"] >= self.novelty_threshold)
        )

        if invoke_slm and self.slm is not None:
            slm_out = self.slm.evaluate_semantic_value(feats["context_text"])
            # Blend SLM semantic score with physical severity to prevent 0.5B calibration drift
            slm_nu = float(slm_out["semantic_value"])
            stat_nu = 1.0 / (1.0 + math.exp(-6.0 * (feats["novelty_score"] - 0.42)))
            nu_k = round(min(1.0, max(0.05, 0.70 * slm_nu + 0.30 * stat_nu)), 4)

            result = {
                "nu_k": nu_k,
                "used_slm": True,
                "category": slm_out["category"],
                "diagnosis": slm_out["diagnosis"],
                "wall_latency_ms": slm_out["wall_latency_ms"],
                "cpu_time_ms": slm_out["cpu_time_ms"],
                "energy_joules": slm_out["energy_joules"],
            }
        else:
            # Lightweight statistical path (no SLM overhead for routine packets)
            raw_val = feats["novelty_score"]
            nu_k = 1.0 / (1.0 + math.exp(-6.0 * (raw_val - 0.45)))
            nu_k = round(min(1.0, max(0.05, nu_k)), 4)
            result = {
                "nu_k": nu_k,
                "used_slm": False,
                "category": "ROUTINE" if nu_k < 0.40 else ("WARNING" if nu_k < 0.75 else "CRITICAL"),
                "diagnosis": "nominal steady-state (fast edge gate)",
                "wall_latency_ms": 0.1,
                "cpu_time_ms": 0.1,
                "energy_joules": 0.0003,
            }

        # Update node history
        self.history.setdefault(node, []).append(telemetry)
        if len(self.history[node]) > 20:
            self.history[node].pop(0)

        return result

    def generate_semantic_summary(self, window: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Summarizes a buffered window of telemetry using the SLM (if enabled)
        or statistical synthesis.
        """
        if not window:
            return {"window_size": 0, "nodes_involved": [], "summary_text": "Empty window", "aggregated_metrics": {}}

        nodes = sorted(set(int(m["node"]) for m in window))
        temps = [float(m["temp"]) for m in window]
        vibs = [float(m["vib"]) for m in window]
        bats = [int(m.get("bat", 100)) for m in window]
        alerts = [m for m in window if float(m.get("voi_score", 0.0)) >= 0.40]

        avg_temp = sum(temps) / len(temps)
        min_temp = min(temps)
        max_temp = max(temps)
        avg_vib = sum(vibs) / len(vibs)
        max_vib = max(vibs)

        health = "HEALTHY" if not alerts else "ATTENTION_REQUIRED"

        slm_metrics = {"wall_latency_ms": 0.0, "cpu_time_ms": 0.0, "energy_joules": 0.0, "used_slm": False}

        if self.mode in ("hybrid_slm", "always_slm") and self.slm is not None:
            batch_prompt = (
                f"Batch of {len(window)} readings from nodes {nodes}: "
                f"average temp {avg_temp:.1f}C (min {min_temp:.1f}, max {max_temp:.1f}), "
                f"average vibration {avg_vib:.2f}g (max {max_vib:.2f}g), "
                f"{len(alerts)} elevated alerts, battery {min(bats)}-{max(bats)}%. "
                "Write the 1-sentence cloud summary:"
            )
            slm_sum = self.slm.summarize_window(batch_prompt)
            diagnosis = slm_sum["summary_text"]
            slm_metrics = {
                "wall_latency_ms": slm_sum["wall_latency_ms"],
                "cpu_time_ms": slm_sum["cpu_time_ms"],
                "energy_joules": slm_sum["energy_joules"],
                "used_slm": True,
            }
        else:
            if not alerts:
                diagnosis = (
                    f"All {len(nodes)} motes operating stably within nominal thresholds "
                    f"(avg {avg_temp:.1f}C, {avg_vib:.2f}g)."
                )
            else:
                diagnosis = (
                    f"Observed {len(alerts)} transient drifts across nodes {nodes}. "
                    f"Peak Temp: {max_temp:.1f}C, Peak Vib: {max_vib:.2f}g across {len(window)} samples."
                )

        return {
            "window_size": len(window),
            "nodes_involved": nodes,
            "summary_text": diagnosis,
            "aggregated_metrics": {
                "health": health,
                "avg_temp": round(avg_temp, 2),
                "max_temp": round(max_temp, 2),
                "avg_vib": round(avg_vib, 2),
                "max_vib": round(max_vib, 2),
                "anomalies_count": len(alerts),
            },
            "slm_metrics": slm_metrics,
        }
