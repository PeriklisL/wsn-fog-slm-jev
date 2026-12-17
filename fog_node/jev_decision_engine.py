"""
Joint Energy-Value (JEV) Decision Engine
Autonomous Agent deciding between Caching, Summarization, and Direct Cloud Forwarding
by maximizing the Joint Energy-Value Utility Function U(a).
"""

import json
import time
from typing import Any, Dict, List, Optional, Tuple

import psutil
import requests

from fog_node.semantic_evaluator import SemanticEvaluator


class JEVDecisionEngine:
    def __init__(
        self,
        cloud_url: str = "http://127.0.0.1:8000",
        w_value: float = 0.55,
        w_energy: float = 0.20,
        w_telecom: float = 0.25,
        cache_limit: int = 16,
        evaluator_mode: str = "hybrid_slm",
        evaluator: Optional[SemanticEvaluator] = None,
    ):
        self.cloud_url = cloud_url
        self.w_v = w_value
        self.w_e = w_energy
        self.w_t = w_telecom
        self.cache_limit = cache_limit
        self.fog_pressure_override: Optional[float] = None

        self.evaluator = evaluator if evaluator is not None else SemanticEvaluator(mode=evaluator_mode)
        self.cache_buffer: List[Dict[str, Any]] = []

        # Profiling statistics
        self.stats = {
            "total_processed": 0,
            "actions_caching": 0,
            "actions_summarization": 0,
            "actions_direct_forward": 0,
            "slm_eval_invocations": 0,
            "slm_summary_invocations": 0,
            "slm_skipped_redundant": 0,
            "total_backhaul_bytes": 0,
            "fog_wall_latency_ms": 0.0,
            "fog_cpu_time_ms": 0.0,
            "fog_energy_joules": 0.0,
        }

    def _get_fog_pressure(self) -> float:
        """Returns normalized Fog CPU load pressure in [0.0, 1.0] (or parametric override if set)."""
        if self.fog_pressure_override is not None:
            return min(1.0, max(0.0, float(self.fog_pressure_override)))
        return min(1.0, psutil.cpu_percent(interval=None) / 100.0)

    def _compute_utilities(self, nu_k: float, buf_ratio: float, fog_pressure: float) -> Dict[str, float]:
        """
        Evaluates U(a) = Value_Term(a) - w_e * E_fog(a) - w_t * C_backhaul(a)
        for each candidate action a in {CACHE, SUMMARIZE, DIRECT_FORWARD}.
        """
        e_cache = 0.02
        e_summary = 0.45 * (1.0 + 0.5 * fog_pressure)
        e_direct = 0.08

        c_cache = 0.00
        c_summary = 0.20
        c_direct = 0.85

        # Value & timeliness terms
        v_cache = (1.0 - nu_k) * (1.0 - 0.85 * (buf_ratio ** 2))
        v_summary = 0.35 + 0.45 * buf_ratio + 0.20 * nu_k
        v_direct = 1.75 * nu_k - 0.20

        u_cache = self.w_v * v_cache - self.w_e * e_cache - self.w_t * c_cache
        u_summary = self.w_v * v_summary - self.w_e * e_summary - self.w_t * c_summary
        u_direct = self.w_v * v_direct - self.w_e * e_direct - self.w_t * c_direct

        # Do not summarize an empty/single-item cache unless forced by overload
        if len(self.cache_buffer) < 2:
            u_summary -= 0.50

        return {
            "CACHE": round(u_cache, 4),
            "SUMMARIZE": round(u_summary, 4),
            "DIRECT_FORWARD": round(u_direct, 4),
        }

    def process_telemetry(self, raw_telemetry: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
        """
        Executes one JEV decision cycle for an incoming WSN telemetry packet.
        Returns (selected_action, details).
        """
        self.stats["total_processed"] += 1
        t_start = time.perf_counter()

        # Step 1: Semantic Evaluation (Hybrid SLM or Always-SLM or Heuristic)
        eval_res = self.evaluator.compute_semantic_value(raw_telemetry)
        nu_k = eval_res["nu_k"]

        if eval_res["used_slm"]:
            self.stats["slm_eval_invocations"] += 1
        else:
            self.stats["slm_skipped_redundant"] += 1

        self.stats["fog_cpu_time_ms"] += eval_res["cpu_time_ms"]
        self.stats["fog_energy_joules"] += eval_res["energy_joules"]

        # Enrich telemetry copy without mutating original caller dict unexpectedly
        telemetry = dict(raw_telemetry)
        telemetry["voi_score"] = nu_k
        telemetry["timestamp"] = time.time()

        # Step 2: Evaluate JEV Utility Function and select argmax_a U(a)
        buf_ratio = min(1.0, len(self.cache_buffer) / max(1, self.cache_limit))
        fog_pressure = self._get_fog_pressure()
        utilities = self._compute_utilities(nu_k, buf_ratio, fog_pressure)
        action = max(utilities, key=utilities.get)
        if action == "CACHE" and len(self.cache_buffer) >= self.cache_limit:
            action = "SUMMARIZE"

        result_details: Dict[str, Any] = {
            "nu_k": nu_k,
            "action": action,
            "utilities": utilities,
            "used_slm_eval": eval_res["used_slm"],
            "category": eval_res["category"],
            "diagnosis": eval_res["diagnosis"],
        }

        # Step 3: Execute Selected Action
        if action == "DIRECT_FORWARD":
            self.stats["actions_direct_forward"] += 1
            self.stats["fog_energy_joules"] += 0.005  # socket tx energy
            bytes_sent = self._forward_to_cloud(telemetry)
            self.stats["total_backhaul_bytes"] += bytes_sent
            result_details["bytes_sent"] = bytes_sent
            result_details["status"] = f"Dispatched immediately ({eval_res['diagnosis']})"

        elif action == "SUMMARIZE":
            self.stats["actions_summarization"] += 1
            self.cache_buffer.append(telemetry)
            summary_payload = self.evaluator.generate_semantic_summary(self.cache_buffer)
            sum_metrics = summary_payload.get("slm_metrics", {})
            if sum_metrics.get("used_slm"):
                self.stats["slm_summary_invocations"] += 1
            self.stats["fog_cpu_time_ms"] += sum_metrics.get("cpu_time_ms", 0.0)
            self.stats["fog_energy_joules"] += sum_metrics.get("energy_joules", 0.0) + 0.005

            bytes_sent = self._send_summary_to_cloud(summary_payload)
            self.stats["total_backhaul_bytes"] += bytes_sent
            result_details["bytes_sent"] = bytes_sent
            result_details["summary"] = summary_payload["summary_text"]
            self.cache_buffer.clear()

        else:  # CACHE
            self.stats["actions_caching"] += 1
            self.stats["fog_energy_joules"] += 0.0001
            self.cache_buffer.append(telemetry)
            result_details["bytes_sent"] = 0
            result_details["buffered_count"] = len(self.cache_buffer)

        total_wall_ms = (time.perf_counter() - t_start) * 1000.0
        self.stats["fog_wall_latency_ms"] += total_wall_ms
        result_details["wall_latency_ms"] = round(total_wall_ms, 2)

        return action, result_details

    def _forward_to_cloud(self, telemetry: Dict[str, Any]) -> int:
        """Sends raw urgent packet to Cloud API and returns exact JSON payload byte size."""
        payload = {
            "node": telemetry["node"],
            "seq": telemetry["seq"],
            "temp": telemetry["temp"],
            "vib": telemetry["vib"],
            "bat": telemetry["bat"],
            "event": telemetry.get("event", "ANOMALY_DETECTED"),
            "voi_score": telemetry["voi_score"],
            "timestamp": telemetry["timestamp"],
        }
        body = json.dumps(payload).encode("utf-8")
        try:
            requests.post(
                f"{self.cloud_url}/api/telemetry/urgent",
                data=body,
                headers={"Content-Type": "application/json"},
                timeout=0.5,
            )
        except Exception:
            pass
        return len(body)

    def _send_summary_to_cloud(self, summary: Dict[str, Any]) -> int:
        """Sends aggregated semantic summary to Cloud API and returns exact JSON payload byte size."""
        payload = {
            "window_size": summary["window_size"],
            "nodes_involved": summary["nodes_involved"],
            "summary_text": summary["summary_text"],
            "aggregated_metrics": summary["aggregated_metrics"],
            "timestamp": time.time(),
        }
        body = json.dumps(payload).encode("utf-8")
        try:
            requests.post(
                f"{self.cloud_url}/api/telemetry/summary",
                data=body,
                headers={"Content-Type": "application/json"},
                timeout=0.5,
            )
        except Exception:
            pass
        return len(body)
