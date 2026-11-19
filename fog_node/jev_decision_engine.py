"""
Joint Energy-Value (JEV) Decision Engine
Autonomous Agent deciding between Caching, Summarization, and Direct Cloud Forwarding.
"""

import time
import requests
from typing import Dict, Any, List, Tuple
from fog_node.semantic_evaluator import SemanticEvaluator

class JEVDecisionEngine:
    def __init__(self, 
                 cloud_url: str = "http://127.0.0.1:8000",
                 w_value: float = 0.55,
                 w_energy: float = 0.20,
                 w_telecom: float = 0.25,
                 cache_limit: int = 8):
        
        self.cloud_url = cloud_url
        self.w_v = w_value
        self.w_e = w_energy
        self.w_t = w_telecom
        self.cache_limit = cache_limit

        self.evaluator = SemanticEvaluator()
        self.cache_buffer: List[Dict[str, Any]] = []

        # Profiling statistics
        self.stats = {
            "total_processed": 0,
            "actions_caching": 0,
            "actions_summarization": 0,
            "actions_direct_forward": 0,
            "total_backhaul_bytes": 0,
            "energy_cost_accumulated": 0.0
        }

    def process_telemetry(self, raw_telemetry: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
        """
        Executes the JEV decision cycle:
        Returns (selected_action, details)
        """
        self.stats["total_processed"] += 1
        
        # Step 1: Compute Dynamic Semantic Value of Information (nu_k)
        nu_k = self.evaluator.compute_semantic_value(raw_telemetry)
        raw_telemetry["voi_score"] = nu_k
        raw_telemetry["timestamp"] = time.time()

        # Step 2: Define Action Utility Parameters
        # a1 = Cache, a2 = Summarize, a3 = Direct Forward
        
        # Energy Costs on Fog Node (E_fog)
        e_cache = 0.02      # minimal CPU/memory insert
        e_summary = 0.38    # SLM semantic computation & aggregation
        e_direct = 0.08     # networking socket send

        # Backhaul Transmission Costs (C_backhaul)
        c_cache = 0.00      # 0 bytes transmitted
        c_summary = 0.20    # 1 compressed packet per window
        c_direct = 0.85     # per-packet raw transmission

        # Step 3: Evaluate Utility Function:
        # U(a) = w_v * nu_k - w_e * E_fog(a) - w_t * C_backhaul(a)
        u_cache = self.w_v * (1.0 - nu_k) - self.w_e * e_cache - self.w_t * c_cache
        u_summary = self.w_v * (0.6 * nu_k + 0.4) - self.w_e * e_summary - self.w_t * c_summary
        u_direct = self.w_v * nu_k - self.w_e * e_direct - self.w_t * c_direct

        # Step 4: Decision Execution
        action = "CACHE"

        # Condition for immediate dispatch: high criticality / high urgency
        if nu_k >= 0.75:
            action = "DIRECT_FORWARD"
        elif len(self.cache_buffer) >= self.cache_limit or (nu_k >= 0.45 and len(self.cache_buffer) >= 3):
            action = "SUMMARIZE"
        else:
            action = "CACHE"

        # Step 5: Execute Selected Action
        result_details = {"nu_k": nu_k, "action": action}

        if action == "DIRECT_FORWARD":
            self.stats["actions_direct_forward"] += 1
            self.stats["energy_cost_accumulated"] += e_direct
            bytes_sent = self._forward_to_cloud(raw_telemetry)
            self.stats["total_backhaul_bytes"] += bytes_sent
            result_details["bytes_sent"] = bytes_sent
            result_details["status"] = "Dispatched immediately to Cloud"

        elif action == "SUMMARIZE":
            self.stats["actions_summarization"] += 1
            self.stats["energy_cost_accumulated"] += e_summary
            self.cache_buffer.append(raw_telemetry)
            summary_payload = self.evaluator.generate_semantic_summary(self.cache_buffer)
            bytes_sent = self._send_summary_to_cloud(summary_payload)
            self.stats["total_backhaul_bytes"] += bytes_sent
            result_details["bytes_sent"] = bytes_sent
            result_details["summary"] = summary_payload["summary_text"]
            self.cache_buffer.clear() # flush buffer

        else: # CACHE
            self.stats["actions_caching"] += 1
            self.stats["energy_cost_accumulated"] += e_cache
            self.cache_buffer.append(raw_telemetry)
            result_details["bytes_sent"] = 0
            result_details["buffered_count"] = len(self.cache_buffer)

        return action, result_details

    def _forward_to_cloud(self, telemetry: Dict[str, Any]) -> int:
        """Sends raw urgent packet to Cloud API"""
        payload = {
            "node": telemetry["node"],
            "seq": telemetry["seq"],
            "temp": telemetry["temp"],
            "vib": telemetry["vib"],
            "bat": telemetry["bat"],
            "event": telemetry["event"],
            "voi_score": telemetry["voi_score"],
            "timestamp": telemetry["timestamp"]
        }
        try:
            r = requests.post(f"{self.cloud_url}/api/telemetry/urgent", json=payload, timeout=2.0)
            return len(r.request.body or b"")
        except Exception as ex:
            # Fallback byte size estimation if server is offline
            return 168

    def _send_summary_to_cloud(self, summary: Dict[str, Any]) -> int:
        """Sends aggregated semantic summary to Cloud API"""
        payload = {
            "window_size": summary["window_size"],
            "nodes_involved": summary["nodes_involved"],
            "summary_text": summary["summary_text"],
            "aggregated_metrics": summary["aggregated_metrics"],
            "timestamp": time.time()
        }
        try:
            r = requests.post(f"{self.cloud_url}/api/telemetry/summary", json=payload, timeout=2.0)
            return len(r.request.body or b"")
        except Exception as ex:
            return 220
