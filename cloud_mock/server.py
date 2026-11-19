"""
Mock Cloud Ingestion Server (FastAPI)
Simulates Cloud IoT Backend receiving telemetry and summaries from Fog Nodes.
"""

from fastapi import FastAPI, Request
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import time

app = FastAPI(title="Mock Industrial IoT Cloud Backend")

# Statistics tracking
cloud_stats = {
    "urgent_packets": 0,
    "summary_packets": 0,
    "total_bytes_received": 0,
    "events_log": []
}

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

@app.get("/")
def root():
    return {"status": "online", "service": "Cloud IoT Ingestion Engine"}

@app.post("/api/telemetry/urgent")
async def receive_urgent_telemetry(payload: UrgentTelemetry, request: Request):
    body_bytes = len(await request.body())
    cloud_stats["urgent_packets"] += 1
    cloud_stats["total_bytes_received"] += body_bytes
    
    latency = time.time() - payload.timestamp
    entry = {
        "type": "URGENT",
        "node": payload.node,
        "event": payload.event,
        "temp": payload.temp,
        "vib": payload.vib,
        "voi": payload.voi_score,
        "latency_sec": round(latency, 4),
        "bytes": body_bytes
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
        "summary": payload.summary_text,
        "bytes": body_bytes
    }
    cloud_stats["events_log"].append(entry)
    print(f"[CLOUD 📊 SUMMARY] Window: {payload.window_size} msgs | Summary: '{payload.summary_text}' | {body_bytes} bytes")
    return {"status": "acknowledged", "type": "SUMMARY", "processed_bytes": body_bytes}

@app.get("/api/stats")
def get_stats():
    return cloud_stats

@app.post("/api/stats/reset")
def reset_stats():
    global cloud_stats
    cloud_stats = {
        "urgent_packets": 0,
        "summary_packets": 0,
        "total_bytes_received": 0,
        "events_log": []
    }
    return {"status": "reset_ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
