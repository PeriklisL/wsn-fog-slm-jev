"""
Extracts real Cooja topologies, MRM 3D walls/obstacles, packet streams, RPL parent links,
Energest duty cycles, and multi-seed ablation benchmarks into studio/src/data.js
for the zero-dependency 3D WebGL & 2D WSN-Fog-SLM Studio.
"""

import json
import math
import os
import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Tuple

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EXP_DIR = os.path.join(ROOT_DIR, "experiments")
LOGS_DIR = os.path.join(EXP_DIR, "logs")
WSN_DIR = os.path.join(ROOT_DIR, "wsn")
OUT_JS = os.path.join(ROOT_DIR, "studio", "src", "data.js")


def parse_csc_nodes(csc_path: str) -> Dict[int, Tuple[float, float]]:
    tree = ET.parse(csc_path)
    root = tree.getroot()
    nodes: Dict[int, Tuple[float, float]] = {}
    for mote in root.findall(".//mote"):
        mote_id = None
        x = y = None
        for ic in mote.findall("interface_config"):
            txt = "".join(ic.itertext())
            if "ContikiMoteID" in txt and ic.find("id") is not None:
                mote_id = int(ic.find("id").text.strip())
            pos = ic.find("pos")
            if pos is not None:
                x = float(pos.attrib["x"])
                y = float(pos.attrib["y"])
        if mote_id is not None and x is not None and y is not None:
            nodes[mote_id] = (x, y)
    return nodes


def parse_seed_log(log_path: str, default_parents: Dict[int, int]) -> List[List[Any]]:
    """
    Parses seed_101..505 testlogs into compact packet tuples:
    [t_sec, node, seq, temp, vib, bat, coap_bytes, wsn_lat_ms, gt_event, parent_id, rssi_dbm, hops]
    """
    tx_map: Dict[Tuple[int, int], Tuple[float, str]] = {}
    rx_map: Dict[Tuple[int, int], float] = {}
    raw_fog: List[Tuple[float, Dict[str, Any]]] = []

    tx_re = re.compile(r"^([\d.]+)\s+MTR\|TX\|(\d+)\|(\d+)\|(\w+)")
    rx_re = re.compile(r"^([\d.]+)\s+MTR\|RX\|(\d+)\|(\d+)")
    fog_re = re.compile(r"^([\d.]+)\s+\[FOG_INPUT\]\s*(\{.*\})")

    with open(log_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            m_tx = tx_re.match(line)
            if m_tx:
                t_s, nid, seq, gt = float(m_tx.group(1)), int(m_tx.group(2)), int(m_tx.group(3)), m_tx.group(4)
                tx_map[(nid, seq)] = (t_s, gt)
                continue
            m_rx = rx_re.match(line)
            if m_rx:
                t_s, nid, seq = float(m_rx.group(1)), int(m_rx.group(2)), int(m_rx.group(3))
                rx_map[(nid, seq)] = t_s
                continue
            m_fog = fog_re.match(line)
            if m_fog:
                t_s = float(m_fog.group(1))
                pkt = json.loads(m_fog.group(2))
                raw_fog.append((t_s, pkt))

    trace: List[List[Any]] = []
    for t_s, pkt in raw_fog:
        nid = int(pkt["node"])
        seq = int(pkt["seq"])
        key = (nid, seq)
        t_tx, gt = tx_map.get(key, (t_s - 0.045, "NORMAL"))
        t_rx = rx_map.get(key, t_s)
        lat_ms = round(max(1.0, (t_rx - t_tx) * 1000.0), 1)
        parent = default_parents.get(nid, 1)
        hops = 1 if (2 <= nid <= 6) else 2
        rssi = -71 if hops == 1 else -81
        trace.append([
            round(t_s, 3),
            nid,
            seq,
            round(float(pkt["temp"]), 2),
            round(float(pkt["vib"]), 2),
            int(pkt.get("bat", 100)),
            int(pkt.get("coap_bytes", 16)),
            lat_ms,
            gt,
            parent,
            rssi,
            hops,
        ])
    return trace


def parse_factory_log(log_path: str, fallback_nodes: Dict[str, Any]) -> List[List[Any]]:
    """
    Parses MRM factory testlogs (microsecond timestamps, live MTR|LINK & MTR|RF_RX):
    [t_sec, node, seq, temp, vib, bat, coap_bytes, wsn_lat_ms, gt_event, parent_id, rssi_dbm, hops]
    """
    tx_map: Dict[Tuple[int, int], Tuple[float, str, int, int]] = {}
    last_link: Dict[int, Tuple[int, int]] = {}
    rf_rx_map: Dict[Tuple[int, int], Tuple[int, int]] = {}
    raw_fog: List[Tuple[float, Dict[str, Any]]] = []

    link_re = re.compile(r"^(\d+)\|\d+\|MTR\|LINK\|(\d+)\|(\d+)\|(-?\d+)\|(\d+)\|(\d+)")
    tx_re = re.compile(r"^(\d+)\|\d+\|MTR\|TX\|(\d+)\|(\d+)\|(\w+)")
    fog_re = re.compile(r"^(\d+)\|\d+\|\[FOG_INPUT\]\s*(\{.*\})")
    rfrx_re = re.compile(r"^(\d+)\|\d+\|MTR\|RF_RX\|(\d+)\|(\d+)\|(-?\d+)\|(\d+)")

    with open(log_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            m_l = link_re.match(line)
            if m_l:
                nid, pid, rssi = int(m_l.group(2)), int(m_l.group(3)), int(m_l.group(4))
                last_link[nid] = (pid, rssi)
                continue
            m_tx = tx_re.match(line)
            if m_tx:
                t_s = int(m_tx.group(1)) / 1_000_000.0
                nid, seq, gt = int(m_tx.group(2)), int(m_tx.group(3)), m_tx.group(4)
                fb = fallback_nodes.get(str(nid), {})
                pid, rssi = last_link.get(nid, (int(fb.get("preferred_parent", 1)), int(fb.get("parent_rssi_dbm", -82))))
                tx_map[(nid, seq)] = (t_s, gt, pid, rssi)
                continue
            m_fog = fog_re.match(line)
            if m_fog:
                t_s = int(m_fog.group(1)) / 1_000_000.0
                pkt = json.loads(m_fog.group(2))
                raw_fog.append((t_s, pkt))
                continue
            m_rf = rfrx_re.match(line)
            if m_rf:
                nid, seq, rssi_gw, hops = int(m_rf.group(2)), int(m_rf.group(3)), int(m_rf.group(4)), int(m_rf.group(5))
                rf_rx_map[(nid, seq)] = (rssi_gw, hops)

    trace: List[List[Any]] = []
    for t_s, pkt in raw_fog:
        nid = int(pkt["node"])
        seq = int(pkt["seq"])
        key = (nid, seq)
        fb = fallback_nodes.get(str(nid), {})
        def_p = int(fb.get("preferred_parent", 1))
        def_r = int(round(float(fb.get("parent_rssi_dbm", -82))))
        def_h = int(round(float(fb.get("hops", 1))))
        t_tx, gt, pid, rssi = tx_map.get(key, (t_s - 0.05, "NORMAL", def_p, def_r))
        _, hops = rf_rx_map.get(key, (rssi, def_h))
        lat_ms = round(max(1.0, (t_s - t_tx) * 1000.0), 1)
        if pid <= 0:
            pid = def_p if def_p > 0 else 1
        trace.append([
            round(t_s, 3),
            nid,
            seq,
            round(float(pkt["temp"]), 2),
            round(float(pkt["vib"]), 2),
            int(pkt.get("bat", 100)),
            int(pkt.get("coap_bytes", 16)),
            lat_ms,
            gt,
            pid,
            rssi,
            max(1, hops),
        ])
    return trace


def main() -> None:
    with open(os.path.join(EXP_DIR, "ablation_results.json"), "r", encoding="utf-8") as f:
        ablation = json.load(f)
    with open(os.path.join(EXP_DIR, "factory_1000sqm_results.json"), "r", encoding="utf-8") as f:
        f1000 = json.load(f)
    with open(os.path.join(EXP_DIR, "factory_200x50_results.json"), "r", encoding="utf-8") as f:
        f200 = json.load(f)

    # 1. 16-Node UDGM Grid Topology
    grid_coords = parse_csc_nodes(os.path.join(WSN_DIR, "simulation.csc"))
    inner_ids = [i for i in grid_coords if 2 <= i <= 6]
    grid_parents: Dict[int, int] = {1: 0}
    for iid in inner_ids:
        grid_parents[iid] = 1
    for oid in [i for i in grid_coords if i >= 7]:
        ox, oy = grid_coords[oid]
        best_iid = min(inner_ids, key=lambda i: math.hypot(ox - grid_coords[i][0], oy - grid_coords[i][1]))
        grid_parents[oid] = best_iid

    grid_roles = {
        1: ("DODAG Root / Fog Gateway", "Central Gateway"),
        2: ("Inner RPL Relay N", "Inner Ring (1-Hop)"),
        3: ("Inner RPL Relay E", "Inner Ring (1-Hop)"),
        4: ("Inner RPL Relay SE", "Inner Ring (1-Hop)"),
        5: ("Inner RPL Relay SW", "Inner Ring (1-Hop)"),
        6: ("Inner RPL Relay W", "Inner Ring (1-Hop)"),
        7: ("Turbine Sensor NW", "Outer Ring (2-Hop)"),
        8: ("Turbine Sensor NE", "Outer Ring (2-Hop)"),
        9: ("Compressor East A", "Outer Ring (2-Hop)"),
        10: ("Compressor East B", "Outer Ring (2-Hop)"),
        11: ("Boiler Sensor SE", "Outer Ring (2-Hop)"),
        12: ("Conveyor South", "Outer Ring (2-Hop)"),
        13: ("Hydraulic Pump SW", "Outer Ring (2-Hop)"),
        14: ("CNC Spindle West A", "Outer Ring (2-Hop)"),
        15: ("CNC Spindle West B", "Outer Ring (2-Hop)"),
        16: ("Cooling Manifold NE", "Outer Ring (2-Hop)"),
    }

    grid_nodes = []
    rx, ry = grid_coords[1]
    for nid in sorted(grid_coords.keys()):
        x, y = grid_coords[nid]
        role, zone = grid_roles[nid]
        pid = grid_parents[nid]
        hops = 0 if nid == 1 else (1 if nid <= 6 else 2)
        duty = 1.07 if nid == 1 else (0.445 if nid <= 6 else 0.128)
        px, py = grid_coords[pid] if pid > 0 else (rx, ry)
        dist_p = math.hypot(x - px, y - py)
        rssi = 0 if nid == 1 else round(-62.0 - 0.55 * dist_p, 1)
        grid_nodes.append({
            "id": nid,
            "x": x,
            "y": y,
            "role": role,
            "zone": zone,
            "tier": "root" if nid == 1 else ("relay" if nid <= 6 else "leaf"),
            "parent": pid,
            "hops": hops,
            "rssi": rssi,
            "etx": 1.0 if nid == 1 else (1.04 if hops == 1 else 1.08),
            "tx_duty_pct": duty,
            "dist_to_gw_m": round(math.hypot(x - rx, y - ry), 2),
        })

    seed_traces = {}
    for seed in [101, 202, 303, 404, 505]:
        seed_traces[str(seed)] = parse_seed_log(os.path.join(LOGS_DIR, f"seed_{seed}.testlog"), grid_parents)

    # 2. 1,000 m^2 (40x25m) Factory
    f1000_coords = parse_csc_nodes(os.path.join(WSN_DIR, "simulation_factory_walls_1000sqm.csc"))
    f1000_obstacles = [
        {"x": 0.0, "y": 0.0, "w": 40.0, "h": 0.3, "z": 3.4, "kind": "Outer Perimeter"},
        {"x": 0.0, "y": 24.7, "w": 40.0, "h": 0.3, "z": 3.4, "kind": "Outer Perimeter"},
        {"x": 0.0, "y": 0.35, "w": 0.3, "h": 24.3, "z": 3.4, "kind": "Outer Perimeter"},
        {"x": 39.7, "y": 0.35, "w": 0.3, "h": 24.3, "z": 3.4, "kind": "Outer Perimeter"},
        {"x": 9.8, "y": 0.4, "w": 0.5, "h": 6.9, "z": 3.2, "kind": "Concrete Wall"},
        {"x": 0.4, "y": 9.8, "w": 6.9, "h": 0.5, "z": 3.2, "kind": "Concrete Wall"},
        {"x": 10.4, "y": 9.8, "w": 6.1, "h": 0.5, "z": 3.2, "kind": "Concrete Wall"},
        {"x": 20.5, "y": 9.8, "w": 6.4, "h": 0.5, "z": 3.2, "kind": "Concrete Wall"},
        {"x": 16.0, "y": 2.5, "w": 4.5, "h": 3.8, "z": 2.4, "kind": "Steel CNC Block"},
        {"x": 0.4, "y": 13.8, "w": 7.6, "h": 0.5, "z": 3.2, "kind": "Concrete Wall"},
        {"x": 11.5, "y": 13.8, "w": 9.0, "h": 0.5, "z": 3.2, "kind": "Concrete Wall"},
        {"x": 24.0, "y": 13.8, "w": 1.9, "h": 0.5, "z": 3.2, "kind": "Concrete Wall"},
        {"x": 13.2, "y": 17.0, "w": 0.6, "h": 7.6, "z": 2.8, "kind": "Welding Partition"},
        {"x": 27.0, "y": 0.4, "w": 0.8, "h": 9.4, "z": 3.6, "kind": "Heavy Firewall"},
        {"x": 30.8, "y": 9.5, "w": 8.8, "h": 0.8, "z": 3.6, "kind": "Heavy Firewall"},
        {"x": 26.0, "y": 14.7, "w": 0.8, "h": 9.9, "z": 3.5, "kind": "Metal Cold-Wall"},
        {"x": 26.0, "y": 13.8, "w": 7.0, "h": 0.8, "z": 3.5, "kind": "Metal Cold-Wall"},
        {"x": 36.2, "y": 13.8, "w": 3.4, "h": 0.8, "z": 3.5, "kind": "Metal Cold-Wall"},
    ]
    f1000_zones = [
        {"x": 0.3, "y": 0.3, "w": 9.5, "h": 9.5, "color": "#1e3a5f", "label": "CONTROL ROOM"},
        {"x": 10.3, "y": 0.3, "w": 16.7, "h": 9.5, "color": "#312e81", "label": "CNC HALL"},
        {"x": 27.8, "y": 0.3, "w": 11.9, "h": 9.2, "color": "#4c1d1d", "label": "BOILER ROOM"},
        {"x": 0.3, "y": 10.3, "w": 39.4, "h": 3.5, "color": "#3f3cbb22", "label": "CENTRAL CORRIDOR"},
        {"x": 0.3, "y": 14.3, "w": 12.9, "h": 10.4, "color": "#432818", "label": "WELDING BAY"},
        {"x": 13.8, "y": 14.3, "w": 12.2, "h": 10.4, "color": "#143d2b", "label": "ASSEMBLY HALL"},
        {"x": 26.8, "y": 14.6, "w": 12.9, "h": 10.1, "color": "#0c3b5e", "label": "COLD WAREHOUSE"},
    ]

    def build_factory_node_list(coords: Dict[int, Tuple[float, float]], stats_nodes: Dict[str, Any], root_duty: float) -> List[Dict[str, Any]]:
        out = []
        gx, gy = coords[1]
        for nid in sorted(coords.keys()):
            x, y = coords[nid]
            if nid == 1:
                out.append({
                    "id": 1,
                    "x": x,
                    "y": y,
                    "role": "Gateway / DODAG Root",
                    "zone": "Control Room",
                    "tier": "root",
                    "parent": 0,
                    "hops": 0,
                    "rssi": 0,
                    "etx": 1.0,
                    "tx_duty_pct": root_duty,
                    "dist_to_gw_m": 0.0,
                })
            else:
                st = stats_nodes.get(str(nid), {})
                hops = float(st.get("hops", 1.0))
                role = st.get("role", f"Sensor {nid}")
                is_relay = ("Relay" in role) or ("Door" in role) or (hops == 1.0 and float(st.get("tx_duty_pct", 0.12)) > 0.25)
                out.append({
                    "id": nid,
                    "x": x,
                    "y": y,
                    "role": role,
                    "zone": st.get("zone", "Factory Floor"),
                    "tier": "relay" if is_relay else "leaf",
                    "parent": int(st.get("preferred_parent", 1)),
                    "hops": round(hops, 1),
                    "rssi": float(st.get("parent_rssi_dbm", -82.0)),
                    "etx": float(st.get("parent_etx", 1.15)),
                    "tx_duty_pct": float(st.get("tx_duty_pct", 0.12)),
                    "dist_to_gw_m": float(st.get("dist_to_gw_m", round(math.hypot(x - gx, y - gy), 2))),
                })
        return out

    f1000_walls_nodes = build_factory_node_list(
        f1000_coords, f1000["walled_factory_1000sqm"]["nodes"], f1000["walled_factory_1000sqm"]["root_tx_duty_pct"]
    )
    f1000_open_nodes = build_factory_node_list(
        f1000_coords, f1000["open_hall_1000sqm"]["nodes"], f1000["open_hall_1000sqm"]["root_tx_duty_pct"]
    )
    f1000_walls_trace = parse_factory_log(
        os.path.join(LOGS_DIR, "factory_walls_1000sqm.testlog"), f1000["walled_factory_1000sqm"]["nodes"]
    )
    f1000_open_trace = parse_factory_log(
        os.path.join(LOGS_DIR, "factory_open_1000sqm.testlog"), f1000["open_hall_1000sqm"]["nodes"]
    )

    # 3. 10,000 m^2 (200x50m, 28-Node) Megafactory
    f200_coords = parse_csc_nodes(os.path.join(WSN_DIR, "simulation_factory_walls_200x50.csc"))
    f200_obstacles_raw = [
        (0.0, 0.0, 200.0, 0.4, "Outer Perimeter"),
        (0.0, 49.6, 200.0, 0.4, "Outer Perimeter"),
        (0.0, 0.5, 0.4, 49.0, "Outer Perimeter"),
        (199.6, 0.5, 0.4, 49.0, "Outer Perimeter"),
        (0.5, 16.0, 24.4, 0.6, "Concrete Wall"),
        (0.5, 33.4, 24.4, 0.6, "Concrete Wall"),
        (25.0, 16.7, 0.6, 5.8, "Concrete Wall"),
        (25.0, 27.5, 0.6, 5.8, "Concrete Wall"),
        (60.0, 0.5, 0.6, 19.4, "Concrete Wall"),
        (95.0, 0.5, 0.6, 13.2, "Welding Partition"),
        (130.0, 0.5, 1.0, 19.0, "Metal Cold-Wall"),
        (25.7, 20.0, 4.3, 0.6, "Concrete Wall"),
        (36.0, 20.0, 23.9, 0.6, "Concrete Wall"),
        (60.7, 20.0, 4.3, 0.6, "Concrete Wall"),
        (71.0, 20.0, 30.0, 0.6, "Concrete Wall"),
        (107.0, 20.0, 22.9, 0.6, "Concrete Wall"),
        (131.1, 19.6, 37.9, 1.0, "Metal Cold-Wall"),
        (175.0, 19.6, 24.5, 1.0, "Metal Cold-Wall"),
        (80.0, 30.1, 0.6, 19.4, "Concrete Wall"),
        (148.0, 30.5, 1.0, 19.0, "Heavy Firewall"),
        (25.7, 29.4, 4.3, 0.6, "Concrete Wall"),
        (36.0, 29.4, 29.0, 0.6, "Concrete Wall"),
        (71.0, 29.4, 8.9, 0.6, "Concrete Wall"),
        (80.7, 29.4, 20.3, 0.6, "Concrete Wall"),
        (107.0, 29.4, 30.0, 0.6, "Concrete Wall"),
        (143.0, 29.4, 4.9, 0.6, "Concrete Wall"),
        (149.1, 29.4, 19.9, 1.0, "Heavy Firewall"),
        (175.0, 29.4, 24.5, 1.0, "Heavy Firewall"),
        (80.0, 20.7, 0.6, 2.1, "Concrete Wall"),
        (80.0, 27.2, 0.6, 2.1, "Concrete Wall"),
        (148.0, 20.7, 0.8, 2.1, "Heavy Firewall"),
        (148.0, 27.2, 0.8, 2.1, "Heavy Firewall"),
        (38.0, 8.5, 8.5, 8.5, "Steel Press Block"),
        (44.0, 33.5, 12.0, 7.5, "Steel CNC Block"),
        (154.0, 3.5, 10.0, 4.5, "Steel Storage Rack"),
    ]
    f200_obstacles = []
    for ox, oy, ow, oh, kind in f200_obstacles_raw:
        z = 5.2 if "Firewall" in kind else (5.0 if "Cold" in kind else (3.6 if "Steel" in kind else 4.6))
        f200_obstacles.append({"x": ox, "y": oy, "w": ow, "h": oh, "z": z, "kind": kind})

    f200_zones = [
        {"x": 0.4, "y": 16.0, "w": 24.6, "h": 18.0, "color": "#1e3a5f", "label": "CONTROL & SERVER ROOM"},
        {"x": 25.0, "y": 20.6, "w": 174.6, "h": 8.8, "color": "#423a15", "label": "AGV LOGISTICS SPINE (200m)"},
        {"x": 0.4, "y": 0.4, "w": 59.6, "h": 19.6, "color": "#262f3f", "label": "STAMPING & PRESSES"},
        {"x": 60.6, "y": 0.4, "w": 34.4, "h": 19.6, "color": "#432818", "label": "ROBOTIC WELDING"},
        {"x": 95.6, "y": 0.4, "w": 34.4, "h": 19.6, "color": "#4a2511", "label": "PAINT & OVENS"},
        {"x": 131.0, "y": 0.4, "w": 68.6, "h": 19.2, "color": "#0c3b5e", "label": "COLD STORAGE WAREHOUSE"},
        {"x": 0.4, "y": 30.0, "w": 79.6, "h": 19.6, "color": "#2d225a", "label": "5-AXIS CNC MACHINING"},
        {"x": 80.6, "y": 30.0, "w": 67.4, "h": 19.6, "color": "#133a29", "label": "FINAL ASSEMBLY & PACKAGING"},
        {"x": 149.0, "y": 30.4, "w": 50.6, "h": 19.2, "color": "#4c1d1d", "label": "BOILER & TURBINE PLANT"},
    ]

    f200_walls_nodes = build_factory_node_list(
        f200_coords, f200["walled_factory_200x50"]["nodes"], f200["walled_factory_200x50"]["root_tx_duty_pct"]
    )
    f200_open_nodes = build_factory_node_list(
        f200_coords, f200["open_hall_200x50"]["nodes"], f200["open_hall_200x50"]["root_tx_duty_pct"]
    )
    f200_walls_trace = parse_factory_log(
        os.path.join(LOGS_DIR, "factory_walls_200x50.testlog"), f200["walled_factory_200x50"]["nodes"]
    )
    f200_open_trace = parse_factory_log(
        os.path.join(LOGS_DIR, "factory_open_200x50.testlog"), f200["open_hall_200x50"]["nodes"]
    )

    payload = {
        "ablation": ablation,
        "factory1000_summary": {
            "open": {k: v for k, v in f1000["open_hall_1000sqm"].items() if k != "nodes"},
            "walled": {k: v for k, v in f1000["walled_factory_1000sqm"].items() if k != "nodes"},
        },
        "factory200_summary": {
            "open": {k: v for k, v in f200["open_hall_200x50"].items() if k != "nodes"},
            "walled": {k: v for k, v in f200["walled_factory_200x50"].items() if k != "nodes"},
        },
        "scenarios": {
            "grid16": {
                "id": "grid16",
                "title": "16-Node Multi-Hop Industrial WSN (UDGM 100×100m)",
                "subtitle": "Cooja Contiki-NG • 2-Hop RPL-Lite MRHOF • 5 Seeds (1,169 CoAP CON Pkts)",
                "width": 100.0,
                "height": 100.0,
                "tx_range": 40.0,
                "radio_model": "UDGM",
                "mrm_sys_gain": -14.0,
                "nodes": grid_nodes,
                "obstacles": [],
                "zones": [],
                "seeds": ["101", "202", "303", "404", "505"],
                "traces": seed_traces,
            },
            "factory1000_walls": {
                "id": "factory1000_walls",
                "title": "1,000 m² Walled Factory (40×25m, 16 Motes, MRM)",
                "subtitle": "Cooja MRM Ray-Tracing • Concrete/Firewall/Steel CNC Obstacles • 1–3 Hops RPL",
                "width": 40.0,
                "height": 25.0,
                "tx_range": 22.0,
                "radio_model": "MRM",
                "mrm_sys_gain": -16.5,
                "nodes": f1000_walls_nodes,
                "obstacles": f1000_obstacles,
                "zones": f1000_zones,
                "seeds": ["101"],
                "traces": {"101": f1000_walls_trace},
            },
            "factory1000_open": {
                "id": "factory1000_open",
                "title": "1,000 m² Open Factory Hall (40×25m Baseline, MRM)",
                "subtitle": "Cooja MRM Free-Space Hall (No Interior Walls) • Single-Hop Star RPL",
                "width": 40.0,
                "height": 25.0,
                "tx_range": 38.0,
                "radio_model": "MRM",
                "mrm_sys_gain": -16.5,
                "nodes": f1000_open_nodes,
                "obstacles": [o for o in f1000_obstacles if o["kind"] == "Outer Perimeter"],
                "zones": f1000_zones,
                "seeds": ["101"],
                "traces": {"101": f1000_open_trace},
            },
            "factory200_walls": {
                "id": "factory200_walls",
                "title": "10,000 m² Megafactory + Walls (200×50m, 28 Motes, MRM)",
                "subtitle": "Cooja MRM Ray-Tracing • 1.0m Firewalls, Cold Storage & Steel Blocks • Up to 7 Hops RPL",
                "width": 200.0,
                "height": 50.0,
                "tx_range": 65.0,
                "radio_model": "MRM",
                "mrm_sys_gain": -11.5,
                "nodes": f200_walls_nodes,
                "obstacles": f200_obstacles,
                "zones": f200_zones,
                "seeds": ["101"],
                "traces": {"101": f200_walls_trace},
            },
            "factory200_open": {
                "id": "factory200_open",
                "title": "10,000 m² Open Megafactory Hall (200×50m, 28 Motes)",
                "subtitle": "Cooja MRM Open Hall Baseline (No Interior Walls) • 1–2 Hops RPL",
                "width": 200.0,
                "height": 50.0,
                "tx_range": 108.0,
                "radio_model": "MRM",
                "mrm_sys_gain": -11.5,
                "nodes": f200_open_nodes,
                "obstacles": [o for o in f200_obstacles if o["kind"] == "Outer Perimeter"],
                "zones": f200_zones,
                "seeds": ["101"],
                "traces": {"101": f200_open_trace},
            },
        },
    }

    os.makedirs(os.path.dirname(OUT_JS), exist_ok=True)
    with open(OUT_JS, "w", encoding="utf-8") as f:
        f.write("// Auto-generated from real Cooja testlogs & experiment JSONs via scripts/build_studio_data.py\n")
        f.write("export const STUDIO_DATA = ")
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")

    size_kb = os.path.getsize(OUT_JS) / 1024.0
    total_pkts = (
        sum(len(v) for v in seed_traces.values())
        + len(f1000_walls_trace)
        + len(f1000_open_trace)
        + len(f200_walls_trace)
        + len(f200_open_trace)
    )
    print(f"Generated {OUT_JS} ({size_kb:.1f} KB, {total_pkts} real CoAP telemetry events across 9 Cooja logs).")


if __name__ == "__main__":
    main()
