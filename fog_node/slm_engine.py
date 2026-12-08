"""
Small Language Model (SLM) Runtime Engine for Edge/Fog Node.
Runs a quantized GGUF model locally via llama-cpp-python and measures
real wall-clock latency, CPU time, RAM footprint, and estimated energy (Joules).
"""

import json
import os
import re
import time
from typing import Any, Dict, Optional

import psutil

try:
    from llama_cpp import Llama
except ImportError:
    Llama = None


DEFAULT_MODEL_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "models", "qwen2.5-0.5b-instruct-q4_k_m.gguf")
)


class SLMEngine:
    """Wrapper around a local quantized SLM with hardware profiling."""

    def __init__(
        self,
        model_path: str = DEFAULT_MODEL_PATH,
        n_ctx: int = 512,
        n_threads: int = 4,
        fog_active_power_watts: float = 3.5,
    ):
        self.model_path = model_path
        self.n_ctx = n_ctx
        self.n_threads = n_threads
        self.fog_active_power_watts = fog_active_power_watts
        self._process = psutil.Process(os.getpid())
        self.llm = None
        self.load_time_s = 0.0

        self.system_eval_prompt = (
            'IoT Edge AI. Output JSON: {"semantic_value": <0.0-1.0>, '
            '"category": "ROUTINE"|"WARNING"|"CRITICAL", "diagnosis": "<short>"}'
        )

        self.few_shot_eval = [
            {
                "role": "user",
                "content": "Node 2: temp=24.0C (normal), vib=0.25g (stable), bat=98%, delta=low.",
            },
            {
                "role": "assistant",
                "content": '{"semantic_value": 0.10, "category": "ROUTINE", "diagnosis": "nominal"}',
            },
            {
                "role": "user",
                "content": "Node 3: temp=48.0C (moderately elevated), vib=1.80g (elevated), bat=89%, delta=gradual.",
            },
            {
                "role": "assistant",
                "content": '{"semantic_value": 0.55, "category": "WARNING", "diagnosis": "moderate drift"}',
            },
            {
                "role": "user",
                "content": "Node 4: temp=37.6C (slightly warm), vib=5.60g (severe shock), bat=94%, delta=sudden spike.",
            },
            {
                "role": "assistant",
                "content": '{"semantic_value": 0.88, "category": "CRITICAL", "diagnosis": "vibration fault"}',
            },
            {
                "role": "user",
                "content": "Node 5: temp=86.5C (extreme overheat), vib=2.40g (elevated), bat=95%, delta=sudden spike.",
            },
            {
                "role": "assistant",
                "content": '{"semantic_value": 0.96, "category": "CRITICAL", "diagnosis": "thermal hazard"}',
            },
        ]

    def load(self) -> None:
        """Lazily loads the GGUF model into memory."""
        if self.llm is not None:
            return
        if Llama is None:
            raise RuntimeError("llama-cpp-python is not installed in the active environment.")
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"SLM GGUF model not found at: {self.model_path}")

        t0 = time.perf_counter()
        self.llm = Llama(
            model_path=self.model_path,
            n_ctx=self.n_ctx,
            n_threads=self.n_threads,
            verbose=False,
        )
        self.load_time_s = time.perf_counter() - t0

    def get_ram_mb(self) -> float:
        """Returns current process RSS memory usage in MB."""
        return round(self._process.memory_info().rss / (1024 * 1024), 2)

    def _measure_energy_joules(self, cpu_time_s: float) -> float:
        """Estimates Fog compute energy in Joules from active CPU execution time."""
        return round(cpu_time_s * self.fog_active_power_watts, 4)

    def evaluate_semantic_value(self, context_text: str) -> Dict[str, Any]:
        """
        Invokes the SLM to evaluate semantic value (nu_k), category, and diagnosis
        from a verbalized telemetry context string.
        """
        self.load()
        t_wall0 = time.perf_counter()
        t_cpu0 = time.process_time()

        response = self.llm.create_chat_completion(
            messages=[{"role": "system", "content": self.system_eval_prompt}]
            + self.few_shot_eval
            + [{"role": "user", "content": context_text}],
            max_tokens=32,
            temperature=0.0,
            response_format={"type": "json_object"},
        )

        cpu_s = time.process_time() - t_cpu0
        wall_ms = (time.perf_counter() - t_wall0) * 1000.0
        raw_text = response["choices"][0]["message"]["content"].strip()

        parsed = self._parse_eval_json(raw_text)
        parsed.update(
            {
                "wall_latency_ms": round(wall_ms, 2),
                "cpu_time_ms": round(cpu_s * 1000.0, 2),
                "energy_joules": self._measure_energy_joules(cpu_s),
                "ram_rss_mb": self.get_ram_mb(),
            }
        )
        return parsed

    def summarize_window(self, batch_stats_text: str) -> Dict[str, Any]:
        """
        Invokes the SLM to generate a concise natural-language cloud summary
        for a buffered batch of sensor readings.
        """
        self.load()
        t_wall0 = time.perf_counter()
        t_cpu0 = time.process_time()

        messages = [
            {
                "role": "system",
                "content": (
                    "You summarize industrial sensor logs into one concise technical status "
                    "sentence for cloud logging (max 25 words). Do not list raw rows."
                ),
            },
            {"role": "user", "content": batch_stats_text},
        ]
        response = self.llm.create_chat_completion(
            messages=messages,
            max_tokens=60,
            temperature=0.1,
        )

        cpu_s = time.process_time() - t_cpu0
        wall_ms = (time.perf_counter() - t_wall0) * 1000.0
        summary_text = response["choices"][0]["message"]["content"].strip()

        return {
            "summary_text": summary_text,
            "wall_latency_ms": round(wall_ms, 2),
            "cpu_time_ms": round(cpu_s * 1000.0, 2),
            "energy_joules": self._measure_energy_joules(cpu_s),
            "ram_rss_mb": self.get_ram_mb(),
        }

    @staticmethod
    def _parse_eval_json(raw_text: str) -> Dict[str, Any]:
        """Safely extracts semantic_value, category, and diagnosis from SLM JSON."""
        try:
            data = json.loads(raw_text)
            val = float(data.get("semantic_value", 0.5))
            val = min(1.0, max(0.0, val))
            cat = str(data.get("category", "WARNING")).upper()
            diag = str(data.get("diagnosis", "telemetry evaluated"))
            return {"semantic_value": round(val, 4), "category": cat, "diagnosis": diag}
        except (ValueError, TypeError, json.JSONDecodeError):
            m = re.search(r"0?\.\d+|1\.0", raw_text)
            val = float(m.group(0)) if m else 0.5
            return {
                "semantic_value": round(min(1.0, max(0.0, val)), 4),
                "category": "WARNING" if val >= 0.4 else "ROUTINE",
                "diagnosis": "fallback parsed telemetry",
            }
