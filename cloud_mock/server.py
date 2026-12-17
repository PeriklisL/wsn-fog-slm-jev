"""
Mock Cloud Ingestion Server (FastAPI)
Simulates Cloud IoT Backend receiving telemetry and summaries from Fog Nodes.
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import os
import time

app = FastAPI(title="Mock Industrial IoT Cloud Backend & 3D Studio Host")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def disable_studio_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/studio"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response

# Statistics tracking (strictly backhaul bytes arriving at Cloud)
cloud_stats: Dict[str, Any] = {
    "urgent_packets": 0,
    "summary_packets": 0,
    "total_bytes_received": 0,
    "events_log": [],
}

# Live 3D Studio telemetry & Fog JEV decision stream (does not alter backhaul byte accounting)
studio_stream: Dict[str, Any] = {
    "seq_cursor": 0,
    "events": [],
    "fog_stats": {},
}

# Live parametric Fog JEV & SLM configuration (synced dynamically between 3D Studio and fog_agent.py)
fog_live_config: Dict[str, Any] = {
    "version": 1,
    "policy": "hybrid_slm",
    "novelty_threshold": 0.25,
    "w_v": 0.55,
    "w_e": 0.20,
    "w_t": 0.25,
    "cache_limit": 16,
    "fog_pressure_override": None,
}


class FogLiveConfigUpdate(BaseModel):
    policy: Optional[str] = None
    novelty_threshold: Optional[float] = None
    w_v: Optional[float] = None
    w_e: Optional[float] = None
    w_t: Optional[float] = None
    cache_limit: Optional[int] = None
    fog_pressure_override: Optional[float] = None


def _push_studio_event(ev: Dict[str, Any]) -> None:
    studio_stream["seq_cursor"] += 1
    ev["cursor"] = studio_stream["seq_cursor"]
    studio_stream["events"].append(ev)
    if len(studio_stream["events"]) > 600:
        studio_stream["events"] = studio_stream["events"][-600:]


class UrgentTelemetry(BaseModel):
    node: int
    seq: int
    temp: float
    vib: float
    bat: int
    event: str
    voi_score: float
    timestamp: float


class SummaryTelemetry(BaseModel):
    window_size: int
    nodes_involved: List[int]
    summary_text: str
    aggregated_metrics: Dict[str, Any]
    timestamp: float


class BatteryTelemetry(BaseModel):
    node: int
    seq: int
    bat: int
    mv: int
    tx_duty_pct: float = 0.0
    status: str = "OK"
    timestamp: float


class StudioDecisionEvent(BaseModel):
    node: int
    seq: int
    temp: float
    vib: float
    bat: int = 100
    nu_k: float
    action: str
    utilities: Dict[str, float] = {}
    used_slm_eval: bool = False
    category: str = "ROUTINE"
    diagnosis: str = ""
    wall_latency_ms: float = 0.0
    bytes_sent: int = 0
    buffered_count: int = 0
    summary: Optional[str] = None
    fog_stats: Optional[Dict[str, Any]] = None


@app.get("/")
def root():
    return {
        "status": "online",
        "service": "Cloud IoT Ingestion Engine",
        "studio_3d_url": "/studio/",
    }


@app.post("/api/telemetry/urgent")
async def receive_urgent_telemetry(payload: UrgentTelemetry, request: Request):
    body_bytes = len(await request.body())
    cloud_stats["urgent_packets"] += 1
    cloud_stats["total_bytes_received"] += body_bytes

    latency = time.time() - payload.timestamp
    entry = {
        "type": "URGENT",
        "node": payload.node,
        "seq": payload.seq,
        "event": payload.event,
        "temp": payload.temp,
        "vib": payload.vib,
        "bat": payload.bat,
        "voi": payload.voi_score,
        "latency_sec": round(latency, 4),
        "bytes": body_bytes,
    }
    cloud_stats["events_log"].append(entry)
    print(f"[CLOUD 🚨 URGENT] Node {payload.node} | Event: {payload.event} (VoI={payload.voi_score:.2f}) | {body_bytes} bytes")
    return {"status": "acknowledged", "type": "URGENT", "processed_bytes": body_bytes}


@app.post("/api/telemetry/summary")
async def receive_summary_telemetry(payload: SummaryTelemetry, request: Request):
    body_bytes = len(await request.body())
    cloud_stats["summary_packets"] += 1
    cloud_stats["total_bytes_received"] += body_bytes

    entry = {
        "type": "SUMMARY",
        "window": payload.window_size,
        "nodes_involved": payload.nodes_involved,
        "summary": payload.summary_text,
        "aggregated_metrics": payload.aggregated_metrics,
        "bytes": body_bytes,
    }
    cloud_stats["events_log"].append(entry)
    print(f"[CLOUD 📊 SUMMARY] Window: {payload.window_size} msgs | Summary: '{payload.summary_text}' | {body_bytes} bytes")
    return {"status": "acknowledged", "type": "SUMMARY", "processed_bytes": body_bytes}


@app.post("/api/telemetry/battery")
async def receive_battery_telemetry(payload: BatteryTelemetry, request: Request):
    body_bytes = len(await request.body())
    cloud_stats["total_bytes_received"] += body_bytes
    entry = {
        "type": "BATTERY",
        "node": payload.node,
        "seq": payload.seq,
        "bat": payload.bat,
        "mv": payload.mv,
        "tx_duty_pct": payload.tx_duty_pct,
        "status": payload.status,
        "bytes": body_bytes,
    }
    cloud_stats["events_log"].append(entry)
    print(f"[CLOUD 🔋 BATTERY] Node {payload.node} | Bat: {payload.bat}% ({payload.mv} mV) | TX Duty: {payload.tx_duty_pct:.2f}% | {payload.status}")
    return {"status": "acknowledged", "type": "BATTERY", "processed_bytes": body_bytes}


@app.post("/api/studio/event")
def receive_studio_event(ev: StudioDecisionEvent):
    data = ev.model_dump() if hasattr(ev, "model_dump") else ev.dict()
    fog_st = data.pop("fog_stats", None)
    if fog_st:
        studio_stream["fog_stats"] = fog_st
    _push_studio_event(data)
    return {"status": "ok", "cursor": studio_stream["seq_cursor"]}


@app.get("/api/live")
def get_live_stream(since: int = 0):
    new_events = [e for e in studio_stream["events"] if e["cursor"] > since]
    return {
        "cursor": studio_stream["seq_cursor"],
        "events": new_events,
        "fog_stats": studio_stream["fog_stats"],
        "cloud_stats": {
            "urgent_packets": cloud_stats["urgent_packets"],
            "summary_packets": cloud_stats["summary_packets"],
            "total_bytes_received": cloud_stats["total_bytes_received"],
            "recent_cloud_log": cloud_stats["events_log"][-25:],
        },
    }


@app.get("/api/fog/config")
def get_fog_config():
    return fog_live_config


@app.post("/api/fog/config")
def update_fog_config(cfg: FogLiveConfigUpdate):
    updates = cfg.model_dump(exclude_none=True) if hasattr(cfg, "model_dump") else cfg.dict(exclude_none=True)
    for k, v in updates.items():
        fog_live_config[k] = v
    fog_live_config["version"] = int(fog_live_config.get("version", 1)) + 1
    print(f"[FOG ⚙ PARAMETRIC CONFIG] Updated live JEV/SLM params -> {fog_live_config}")
    return {"status": "ok", "config": fog_live_config}


@app.get("/api/stats")
def get_stats():
    return cloud_stats


@app.post("/api/stats/reset")
def reset_stats():
    global cloud_stats, studio_stream
    cloud_stats = {
        "urgent_packets": 0,
        "summary_packets": 0,
        "total_bytes_received": 0,
        "events_log": [],
    }
    studio_stream = {
        "seq_cursor": 0,
        "events": [],
        "fog_stats": {},
    }
    return {"status": "reset_ok"}


STUDIO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "studio"))
if os.path.isdir(STUDIO_DIR):
    app.mount("/studio", StaticFiles(directory=STUDIO_DIR, html=True), name="studio")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
