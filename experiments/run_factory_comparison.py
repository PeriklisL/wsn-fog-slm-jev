"""
1,000 m^2 (40m x 25m) Small Factory WSN Experiment (Open Hall vs. Walls/Obstacles with Cooja MRM).
Generates two real Cooja MRM simulation files:
  1. wsn/simulation_factory_open_1000sqm.csc  (40m x 25m open hall, no interior walls)
  2. wsn/simulation_factory_walls_1000sqm.csc (40m x 25m compartmentalized factory with walls & steel CNC block)
Executes both in headless Cooja, extracts real RSSI (dBm), RPL parent tree, hop counts, PDR, latency,
and Energest duty cycles, and renders a 4-panel visual & statistical comparison figure.
"""

import json
import math
import os
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from typing import Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

WORKSPACE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
WSN_DIR = os.path.join(WORKSPACE, "wsn")
LOG_DIR = os.path.join(WORKSPACE, "experiments", "logs")
os.makedirs(LOG_DIR, exist_ok=True)

# ---------------------------------------------------------------------------
# 1,000 m^2 Factory Floorplan (40.0 m x 25.0 m = 1,000 m^2)
# ---------------------------------------------------------------------------
FACTORY_W = 40.0
FACTORY_H = 25.0

# 16 Mote Coordinates (id -> (x, y, role_label, zone_name))
FACTORY_NODES: Dict[int, Tuple[float, float, str, str]] = {
    1:  (4.5,  5.0,  "Gateway / Root",   "Control Room"),
    2:  (9.5,  11.2, "Corridor Relay W", "Central Corridor"),
    3:  (18.5, 12.0, "Corridor Relay M", "Central Corridor"),
    4:  (27.5, 12.0, "Corridor Relay E", "Central Corridor"),
    5:  (34.5, 12.0, "Loading Bay Node", "Central Corridor"),
    6:  (13.5, 5.0,  "CNC Lathe 1",      "CNC Hall"),
    7:  (18.5, 8.2,  "CNC Milling",      "CNC Hall"),
    8:  (24.0, 4.5,  "Hydraulic Press",  "CNC Hall (Shadowed)"),
    9:  (4.0,  21.5, "Welding Robot 1",  "Welding Bay"),
    10: (9.8,  16.0, "Assembly Entry",   "Welding Bay"),
    11: (17.0, 22.0, "Welding Cell 2",   "Assembly Hall"),
    12: (22.0, 16.5, "QA Bench",         "Assembly Hall"),
    13: (29.5, 7.2,  "Air Compressor",   "Boiler Room"),
    14: (37.5, 3.0,  "Main Boiler",      "Boiler Room (Deep)"),
    15: (34.5, 17.5, "Pack Sealer",      "Cold Warehouse"),
    16: (38.0, 22.8, "Cold Corner",      "Cold Warehouse (Deep)"),
}

# Obstacles: (x, y, w, h, kind_label)
# Outer perimeter walls (non-touching corners for numerical stability in MRM 2D ray-tracer)
OUTER_WALLS = [
    (0.0,  0.0,  40.0, 0.3,  "Outer Perimeter"),
    (0.0,  24.7, 40.0, 0.3,  "Outer Perimeter"),
    (0.0,  0.35, 0.3,  24.3, "Outer Perimeter"),
    (39.7, 0.35, 0.3,  24.3, "Outer Perimeter"),
]

# Interior factory walls, heavy firewalls, and solid steel CNC machine bank
INTERIOR_OBSTACLES = [
    # Control Room concrete walls (doorway gap at corner x:7.3..9.8, y:7.3..9.8)
    (9.8,  0.4,  0.5, 6.9,  "Concrete Wall"),
    (0.4,  9.8,  6.9, 0.5,  "Concrete Wall"),
    # CNC Hall to Corridor wall (roll-up doorway at x:16.5..20.5)
    (10.4, 9.8,  6.1, 0.5,  "Concrete Wall"),
    (20.5, 9.8,  6.4, 0.5,  "Concrete Wall"),
    # Solid Steel CNC Machine Bank inside CNC Hall
    (16.0, 2.5,  4.5, 3.8,  "Steel CNC Block"),
    # Corridor to Welding/Assembly wall (doorways at x:8.0..11.5 and x:20.5..24.0)
    (0.4,  13.8, 7.6, 0.5,  "Concrete Wall"),
    (11.5, 13.8, 9.0, 0.5,  "Concrete Wall"),
    (24.0, 13.8, 1.9, 0.5,  "Concrete Wall"),
    # Internal Welding Shield Partition
    (13.2, 17.0, 0.6, 7.6,  "Welding Partition"),
    # Heavy Firewall around Boiler Room (fire-door at x:27.9..30.8, y:9.5..10.3)
    (27.0, 0.4,  0.8, 9.4,  "Heavy Firewall"),
    (30.8, 9.5,  8.8, 0.8,  "Heavy Firewall"),
    # Metal-Clad Insulated Cold-Storage Warehouse (doorway at x:33.0..36.2, y:13.8..14.6)
    (26.0, 14.7, 0.8, 9.9,  "Metal Cold-Wall"),
    (26.0, 13.8, 7.0, 0.8,  "Metal Cold-Wall"),
    (36.2, 13.8, 3.4, 0.8,  "Metal Cold-Wall"),
]

# MRM Radio Parameters (IEEE 802.15.4 2.4 GHz calibrated to Contiki-NG CCA=-95 dBm & link-stats [-90,-60] dBm)
MRM_PARAMS = {
    "frequency": "2400.0",
    "tx_power": "0.0",
    "rx_sensitivity": "-93.0",
    "bg_noise_mean": "-100.0",
    "bg_noise_var": "1.5",
    "snr_threshold": "6.0",
    "system_gain_mean": "-16.5",
    "system_gain_var": "1.5",
    "rt_disallow_direct_path": "false",
    "rt_ignore_non_direct": "false",
    "rt_fspl_on_total_length": "true",
    "rt_max_rays": "2",
    "rt_max_refractions": "2",
    "rt_max_reflections": "0",
    "rt_max_diffractions": "0",
    "rt_refrac_coefficient": "-8.45",
    "rt_reflec_coefficient": "-6.5",
    "obstacle_attenuation": "-18.2",
    "captureEffect": "true",
}


def build_mrm_csc(filepath: str, title: str, obstacles: List[Tuple[float, float, float, float, str]], seed: int = 101) -> None:
    """Writes a Cooja .csc configuration using Multi-path Ray-tracer Medium (MRM)."""
    param_xml = "\n".join(f'      <{k} value="{v}" />' for k, v in MRM_PARAMS.items())
    obst_xml = ""
    if obstacles:
        items = "\n".join(f"        <obst>{x:.2f};{y:.2f};{w:.2f};{h:.2f}</obst>" for x, y, w, h, _ in obstacles)
        obst_xml = f"\n      <obstacles>\n{items}\n      </obstacles>"

    motes_xml = []
    for nid in sorted(FACTORY_NODES.keys()):
        x, y, role, zone = FACTORY_NODES[nid]
        motes_xml.append(
            f"""      <!-- Node {nid}: {role} ({zone}) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="{x:.2f}" y="{y:.2f}" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>{nid}</id></interface_config>
      </mote>"""
        )
    motes_block = "\n".join(motes_xml)

    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<simconf version="2022112801">
  <simulation>
    <title>{title}</title>
    <randomseed>{seed}</randomseed>
    <motedelay_us>1000000</motedelay_us>
    <radiomedium>
      org.contikios.mrm.MRM
{param_xml}{obst_xml}
    </radiomedium>
    <events>
      <logoutput>40000</logoutput>
    </events>
    <motetype>
      org.contikios.cooja.contikimote.ContikiMoteType
      <description>Factory CoAP Sensor Node</description>
      <source>[CONFIG_DIR]/sensor-node.c</source>
      <commands>$(MAKE) -j$(CPUS) sensor-node.cooja TARGET=cooja</commands>
      <firmware>[CONFIG_DIR]/build/cooja/sensor-node.cooja</firmware>
      <moteinterface>org.contikios.cooja.interfaces.Position</moteinterface>
      <moteinterface>org.contikios.cooja.interfaces.Battery</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiVib</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiMoteID</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiRS232</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiBeeper</moteinterface>
      <moteinterface>org.contikios.cooja.interfaces.RimeAddress</moteinterface>
      <moteinterface>org.contikios.cooja.interfaces.IPAddress</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiRadio</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiButton</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiPIR</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiClock</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiLED</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiCFS</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiEEPROM</moteinterface>
      <moteinterface>org.contikios.cooja.interfaces.Mote2MoteRelations</moteinterface>
      <moteinterface>org.contikios.cooja.interfaces.MoteAttributes</moteinterface>
{motes_block}
    </motetype>
  </simulation>
  <plugin>
    org.contikios.cooja.plugins.Visualizer
    <plugin_config>
      <moterelations>true</moterelations>
      <skin>org.contikios.cooja.plugins.skins.IDVisualizerSkin</skin>
      <skin>org.contikios.cooja.plugins.skins.GridVisualizerSkin</skin>
      <skin>org.contikios.cooja.plugins.skins.TrafficVisualizerSkin</skin>
      <skin>org.contikios.mrm.MRMVisualizerSkin</skin>
      <viewport>14.0 0.0 0.0 14.0 30.0 30.0</viewport>
    </plugin_config>
    <bounds x="1" y="1" height="460" width="660" z="3" />
  </plugin>
  <plugin>
    org.contikios.cooja.plugins.LogListener
    <plugin_config>
      <filter>FOG_INPUT</filter>
      <formatted_time />
      <coloring />
    </plugin_config>
    <bounds x="665" y="1" height="460" width="620" z="2" />
  </plugin>
  <plugin>
    org.contikios.cooja.plugins.ScriptRunner
    <plugin_config>
      <scriptfile>[CONFIG_DIR]/simulation_factory.js</scriptfile>
      <active>true</active>
    </plugin_config>
    <bounds x="1" y="465" height="260" width="1284" z="1" />
  </plugin>
</simconf>
"""
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(xml)


def run_cooja_headless(csc_filename: str, out_log: str) -> None:
    """Runs Cooja headless inside Contiki-NG container and copies COOJA.testlog."""
    testlog_in_wsn = os.path.join(WSN_DIR, "COOJA.testlog")
    testlog_in_cooja = os.path.join(WORKSPACE, "contiki-ng", "tools", "cooja", "COOJA.testlog")
    for p in (testlog_in_wsn, testlog_in_cooja):
        if os.path.exists(p):
            os.remove(p)

    cmd = [
        os.path.join(WORKSPACE, "scripts", "run_contiki.sh"),
        "bash",
        "-c",
        f"cd /home/user/workspace/wsn && java -Xshare:off -jar /home/user/contiki-ng/tools/cooja/build/libs/cooja.jar --no-gui /home/user/workspace/wsn/{csc_filename}",
    ]
    print(f"▶ Running Cooja MRM simulation: {csc_filename} ...")
    res = subprocess.run(cmd, cwd=WORKSPACE, capture_output=True, text=True)
    if res.returncode != 0:
        print("STDOUT:", res.stdout[-1500:])
        print("STDERR:", res.stderr[-1500:])
        raise RuntimeError(f"Cooja simulation {csc_filename} failed with code {res.returncode}")

    src_log = testlog_in_wsn if os.path.exists(testlog_in_wsn) else testlog_in_cooja
    if not os.path.exists(src_log):
        raise FileNotFoundError("COOJA.testlog was not produced by Cooja!")
    shutil.copyfile(src_log, out_log)
    print(f"  ✔ Saved log to {out_log} ({os.path.getsize(out_log)} bytes)")


def parse_factory_log(log_path: str) -> Dict:
    """Extracts TX, RX, latency, hop count, per-node RPL parent & link RSSI, and Energest TX duty."""
    tx_times: Dict[Tuple[int, int], float] = {}
    rx_times: Dict[Tuple[int, int], float] = {}
    tx_per_node = Counter()
    rx_per_node = Counter()
    hops_per_node: Dict[int, List[int]] = defaultdict(list)
    gw_rssi_per_node: Dict[int, List[int]] = defaultdict(list)
    parent_votes: Dict[int, Counter] = defaultdict(Counter)
    parent_rssi_samples: Dict[int, List[int]] = defaultdict(list)
    parent_etx_samples: Dict[int, List[float]] = defaultdict(list)
    energy_last: Dict[int, Tuple[int, int]] = {}  # node -> (tx_ticks, total_ticks)

    with open(log_path, encoding="utf-8", errors="replace") as f:
        for raw in f:
            parts = raw.strip().split("|", 2)
            if len(parts) < 3 or not parts[0].isdigit():
                continue
            sim_us = int(parts[0])
            msg = parts[2]

            if msg.startswith("MTR|TX|"):
                _, _, nid, seq, _ = msg.split("|")
                k = (int(nid), int(seq))
                tx_times[k] = sim_us / 1000.0  # ms
                tx_per_node[int(nid)] += 1
            elif msg.startswith("MTR|RX|"):
                _, _, nid, seq = msg.split("|")
                k = (int(nid), int(seq))
                if k not in rx_times:
                    rx_times[k] = sim_us / 1000.0
                    rx_per_node[int(nid)] += 1
            elif msg.startswith("MTR|RF_RX|"):
                _, _, nid, seq, rssi, hops = msg.split("|")
                gw_rssi_per_node[int(nid)].append(int(rssi))
                hops_per_node[int(nid)].append(int(hops))
            elif msg.startswith("MTR|LINK|"):
                _, _, nid, pid, prssi, petx, rank = msg.split("|")
                nid_i, pid_i, prssi_i = int(nid), int(pid), int(prssi)
                if pid_i > 0:
                    parent_votes[nid_i][pid_i] += 1
                if prssi_i > -100:
                    parent_rssi_samples[nid_i].append(prssi_i)
                parent_etx_samples[nid_i].append(int(petx) / 128.0)
            elif msg.startswith("MTR|ENERGY|"):
                _, _, nid, cpu, lpm, tx, rx, total = msg.split("|")
                if int(total) > 0:
                    energy_last[int(nid)] = (int(tx), int(total))

    latencies = [rx_times[k] - tx_times[k] for k in rx_times if k in tx_times and rx_times[k] >= tx_times[k]]

    node_summary = {}
    gx, gy, _, _ = FACTORY_NODES[1]
    for nid in range(2, 17):
        nx, ny, role, zone = FACTORY_NODES[nid]
        dist_m = math.hypot(nx - gx, ny - gy)
        tx_c = tx_per_node[nid]
        rx_c = rx_per_node[nid]
        pdr = (rx_c / tx_c) if tx_c > 0 else 0.0
        dom_parent = parent_votes[nid].most_common(1)[0][0] if parent_votes[nid] else 0
        med_prssi = float(np.median(parent_rssi_samples[nid])) if parent_rssi_samples[nid] else -95.0
        med_etx = float(np.median(parent_etx_samples[nid])) if parent_etx_samples[nid] else 0.0
        med_hops = float(np.median(hops_per_node[nid])) if hops_per_node[nid] else 0.0
        tx_duty = (100.0 * energy_last[nid][0] / energy_last[nid][1]) if nid in energy_last else 0.0
        node_summary[nid] = {
            "role": role,
            "zone": zone,
            "dist_to_gw_m": round(dist_m, 2),
            "tx": tx_c,
            "rx": rx_c,
            "pdr": round(pdr, 4),
            "preferred_parent": dom_parent,
            "parent_rssi_dbm": round(med_prssi, 1),
            "parent_etx": round(med_etx, 2),
            "hops": round(med_hops, 1),
            "tx_duty_pct": round(tx_duty, 3),
        }

    total_tx = sum(tx_per_node.values())
    total_rx = sum(rx_per_node.values())
    root_tx_duty = (100.0 * energy_last[1][0] / energy_last[1][1]) if 1 in energy_last else 0.0

    return {
        "total_tx": total_tx,
        "total_rx": total_rx,
        "overall_pdr": round(total_rx / total_tx, 4) if total_tx > 0 else 0.0,
        "latency_p50_ms": round(float(np.median(latencies)), 2) if latencies else 0.0,
        "latency_p95_ms": round(float(np.percentile(latencies, 95)), 2) if latencies else 0.0,
        "latencies_ms": latencies,
        "root_tx_duty_pct": round(root_tx_duty, 3),
        "nodes": node_summary,
    }


# ---------------------------------------------------------------------------
# Exact MRM Direct-Ray Signal Map Calculator (matches ChannelModel.java getFSPL & refraction)
# ---------------------------------------------------------------------------
def _segment_rect_intersection_len(x1: float, y1: float, x2: float, y2: float, rect: Tuple[float, float, float, float]) -> float:
    """Liang-Barsky exact intersection length of segment (x1,y1)->(x2,y2) through rectangle (rx,ry,rw,rh)."""
    rx, ry, rw, rh = rect
    dx = x2 - x1
    dy = y2 - y1
    p = [-dx, dx, -dy, dy]
    q = [x1 - rx, (rx + rw) - x1, y1 - ry, (ry + rh) - y1]
    u1, u2 = 0.0, 1.0
    for pi, qi in zip(p, q):
        if abs(pi) < 1e-12:
            if qi < 0:
                return 0.0
        else:
            t = qi / pi
            if pi < 0:
                if t > u2:
                    return 0.0
                if t > u1:
                    u1 = t
            else:
                if t < u1:
                    return 0.0
                if t < u2:
                    u2 = t
    if u1 >= u2:
        return 0.0
    seg_len = math.hypot(dx, dy)
    return (u2 - u1) * seg_len


def compute_direct_rssi_from_gw(px: float, py: float, obstacles: List[Tuple[float, float, float, float, str]]) -> float:
    """Computes MRM direct-path signal strength (dBm) from Gateway N1(4.5, 5.0) to (px, py)."""
    gx, gy, _, _ = FACTORY_NODES[1]
    dist = max(0.5, math.hypot(px - gx, py - gy))
    # ChannelModel.java:381 -> -32.44 - 20*log10(2400) - 20*log10(d/1000) + system_gain_mean
    fspl = -40.044 - 20.0 * math.log10(dist) + float(MRM_PARAMS["system_gain_mean"])
    wall_loss = 0.0
    refrac = float(MRM_PARAMS["rt_refrac_coefficient"])
    atten = float(MRM_PARAMS["obstacle_attenuation"])
    for ox, oy, ow, oh, kind in obstacles:
        if kind == "Outer Perimeter":
            continue
        inter = _segment_rect_intersection_len(gx, gy, px, py, (ox, oy, ow, oh))
        if inter > 1e-4:
            wall_loss += refrac + atten * inter
    return float(MRM_PARAMS["tx_power"]) + fspl + wall_loss


def generate_comparison_figure(open_stats: Dict, wall_stats: Dict, out_png: str) -> None:
    """Renders a 4-panel figure comparing 1000m^2 Open Hall vs 1000m^2 Factory with Walls."""
    fig, axes = plt.subplots(2, 2, figsize=(16.5, 11.5), dpi=300)
    plt.subplots_adjust(hspace=0.30, wspace=0.22)

    xs = np.linspace(0.4, FACTORY_W - 0.4, 160)
    ys = np.linspace(0.4, FACTORY_H - 0.4, 100)

    for idx, (ax, title, stats, obst_list) in enumerate([
        (axes[0, 0], "A. Ανοιχτή Αίθουσα 1.000 m² (40×25 m — Χωρίς Εσωτερικούς Τοίχους)", open_stats, OUTER_WALLS),
        (axes[0, 1], "B. Διαμερισματοποιημένο Εργοστάσιο 1.000 m² (Τοίχοι Οπλ. Σκυροδέματος & Μηχανές CNC)", wall_stats, OUTER_WALLS + INTERIOR_OBSTACLES),
    ]):
        grid = np.zeros((len(ys), len(xs)))
        for iy, yv in enumerate(ys):
            for ix, xv in enumerate(xs):
                grid[iy, ix] = max(-115.0, min(-60.0, compute_direct_rssi_from_gw(xv, yv, obst_list)))

        im = ax.imshow(
            grid,
            extent=[0, FACTORY_W, 0, FACTORY_H],
            origin="lower",
            cmap="RdYlGn",
            vmin=-112,
            vmax=-62,
            alpha=0.80,
            aspect="equal",
        )
        cbar = fig.colorbar(im, ax=ax, fraction=0.030, pad=0.02)
        cbar.set_label("Άμεση Ισχύς Σήματος από N1 (RSSI dBm)", fontsize=9)

        # Draw walls / obstacles
        for ox, oy, ow, oh, kind in obst_list:
            color = "#1f2937" if kind != "Steel CNC Block" else "#374151"
            hatch = "///" if kind == "Steel CNC Block" else None
            rect = patches.Rectangle((ox, oy), ow, oh, linewidth=0.9, edgecolor="black", facecolor=color, hatch=hatch, zorder=4)
            ax.add_patch(rect)
            if kind == "Steel CNC Block":
                ax.text(ox + ow / 2, oy + oh / 2, "CNC\nSteel", color="white", fontsize=7.5, fontweight="bold", ha="center", va="center", zorder=5)

        # Zone annotations on Panel B
        if idx == 1:
            zone_labels = [
                (5.0, 1.3, "Control Room"),
                (19.0, 10.65, "Κεντρικός Διάδρομος (Waveguide)"),
                (13.1, 1.3, "Αίθουσα CNC"),
                (7.8, 23.7, "Συγκολλήσεις"),
                (20.8, 23.7, "Συναρμολόγηση"),
                (33.5, 1.3, "Λεβητοστάσιο (Firewall)"),
                (31.8, 23.7, "Ψυχρή Αποθήκη"),
            ]
            for zx, zy, zt in zone_labels:
                ax.text(zx, zy, zt, fontsize=7.1, fontweight="bold", color="#111827",
                        bbox=dict(boxstyle="round,pad=0.18", facecolor="white", alpha=0.78, edgecolor="none"),
                        ha="center", va="center", zorder=6)

        # Draw measured RPL parent arrows
        for nid, ninfo in stats["nodes"].items():
            pid = ninfo["preferred_parent"]
            if pid in FACTORY_NODES:
                x1, y1, _, _ = FACTORY_NODES[nid]
                x2, y2, _, _ = FACTORY_NODES[pid]
                ax.annotate(
                    "",
                    xy=(x2, y2),
                    xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color="#1d4ed8", lw=1.45, alpha=0.88, shrinkA=6, shrinkB=6),
                    zorder=7,
                )

        # Draw nodes
        for nid, (nx, ny, _, _) in FACTORY_NODES.items():
            if nid == 1:
                ax.scatter([nx], [ny], s=210, marker="*", facecolor="#dc2626", edgecolor="white", linewidth=1.3, zorder=9)
            else:
                hops = stats["nodes"][nid]["hops"]
                ncolor = "#2563eb" if hops <= 1.5 else ("#d97706" if hops <= 2.5 else "#7c3aed")
                ax.scatter([nx], [ny], s=105, marker="o", facecolor=ncolor, edgecolor="white", linewidth=1.1, zorder=8)
            dy_off = -1.75 if nid in (9, 11, 16) else 0.90
            ax.text(nx, ny + dy_off, f"N{nid}", fontsize=7.8, fontweight="bold", ha="center", va="bottom",
                    color="black", bbox=dict(boxstyle="round,pad=0.12", facecolor="white", alpha=0.82, edgecolor="none"), zorder=10)

        ax.set_title(
            f"{title}\nPDR = {stats['overall_pdr']*100:.1f}% | Διάμεση Καθυστέρηση = {stats['latency_p50_ms']:.1f} ms (p95 = {stats['latency_p95_ms']:.1f} ms)",
            fontsize=10.5,
            fontweight="bold",
        )
        ax.set_xlabel("Μήκος Εργοστασίου X (m)")
        ax.set_ylabel("Πλάτος Εργοστασίου Y (m)")
        ax.set_xlim(0, FACTORY_W)
        ax.set_ylim(0, FACTORY_H)

    # Panel C: Direct Signal & Parent Link RSSI vs Distance to Gateway
    ax3 = axes[1, 0]
    dists = [open_stats["nodes"][n]["dist_to_gw_m"] for n in range(2, 17)]
    direct_open = [compute_direct_rssi_from_gw(FACTORY_NODES[n][0], FACTORY_NODES[n][1], OUTER_WALLS) for n in range(2, 17)]
    direct_walls = [compute_direct_rssi_from_gw(FACTORY_NODES[n][0], FACTORY_NODES[n][1], OUTER_WALLS + INTERIOR_OBSTACLES) for n in range(2, 17)]
    rpl_link_walls = [wall_stats["nodes"][n]["parent_rssi_dbm"] for n in range(2, 17)]

    ax3.scatter(dists, direct_open, color="#16a34a", s=65, label="Άμεσο Σήμα προς N1 (Χωρίς Τοίχους — FSPL)", zorder=4)
    ax3.scatter(dists, direct_walls, color="#dc2626", marker="x", s=70, linewidths=2.0, label="Άμεσο Σήμα προς N1 (Με Τοίχους & CNC — Σκίαση)", zorder=4)
    ax3.scatter(dists, rpl_link_walls, color="#2563eb", marker="^", s=65, label="Πραγματικό RSSI Επιλεγμένης Ζεύξης RPL (Multi-Hop μέσω Θυρών)", zorder=5)

    for i, nid in enumerate(range(2, 17)):
        if nid in (2, 5, 8, 9, 14, 16):
            ax3.annotate(f"N{nid}", (dists[i], direct_walls[i]), textcoords="offset points", xytext=(4, -9), fontsize=7.5, color="#991b1b", fontweight="bold")
            ax3.annotate(f"N{nid}", (dists[i], rpl_link_walls[i]), textcoords="offset points", xytext=(4, 4), fontsize=7.5, color="#1e40af")

    ax3.axhline(-93.0, color="#6b7280", linestyle="--", linewidth=1.2, label="Κατώφλι Ευαισθησίας Δέκτη (-93.0 dBm / SNR ≥ 6 dB)")
    ax3.set_title("C. Εξασθένηση Σήματος (RSSI) συναρτήσει Απόστασης & Τοίχων", fontsize=10.5, fontweight="bold")
    ax3.set_xlabel("Ευκλείδεια Απόσταση από Πύλη N1 (m)")
    ax3.set_ylabel("Ισχύς Λαμβανόμενου Σήματος RSSI (dBm)")
    ax3.set_ylim(-198, -46)
    ax3.grid(True, linestyle=":", alpha=0.5)
    ax3.legend(loc="upper center", ncol=2, fontsize=7.4, framealpha=0.94)

    # Panel D: Hop Count Distribution & Corridor Relay Energest Bottleneck
    ax4 = axes[1, 1]
    nodes_list = list(range(2, 17))
    x_pos = np.arange(len(nodes_list))
    width = 0.38
    duty_open = [open_stats["nodes"][n]["tx_duty_pct"] for n in nodes_list]
    duty_walls = [wall_stats["nodes"][n]["tx_duty_pct"] for n in nodes_list]
    hops_walls = [int(round(wall_stats["nodes"][n]["hops"])) for n in nodes_list]

    bars1 = ax4.bar(x_pos - width / 2, duty_open, width, label="Ανοιχτό 1.000 m² (1-Hop Κατανομή)", color="#86efac", edgecolor="#15803d")
    bars2 = ax4.bar(x_pos + width / 2, duty_walls, width, label="Εργοστάσιο με Τοίχους (Multi-Hop RPL)", color="#f97316", edgecolor="#9a3412")

    for bx, hval in zip(bars2, hops_walls):
        if hval > 0:
            ax4.text(bx.get_x() + bx.get_width() / 2, bx.get_height() + 0.015, f"{hval}h",
                     ha="center", va="bottom", fontsize=7.5, fontweight="bold", color="#7c2d12")

    ax4.set_xticks(x_pos)
    ax4.set_xticklabels([f"N{n}" for n in nodes_list], fontsize=8.5)
    ax4.set_title("D. Ανακατανομή Κύκλου Εκπομπής (Energest TX %) & Αλμάτων (Hops) ανά Κόμβο", fontsize=10.5, fontweight="bold")
    ax4.set_xlabel("Κόμβοι Αισθητήρων (πάνω από τις μπάρες: αριθμός αλμάτων 'Xh' στο εργοστάσιο με τοίχους)")
    ax4.set_ylabel("Energest Radio TX Duty Cycle (%)")
    ax4.set_ylim(0, max(max(duty_walls, default=0.5) * 1.25, 0.4))
    ax4.grid(True, axis="y", linestyle=":", alpha=0.5)
    ax4.legend(loc="upper right", fontsize=8.5)

    fig.suptitle(
        "Πειραματική Σύγκριση Εργοστασίου 1.000 m² (40×25 m) στο Cooja MRM: Επίδραση Τοίχων & Αποστάσεων στη Λήψη Σήματος (RSSI) και την Κατανομή RPL",
        fontsize=12.5,
        fontweight="bold",
        y=0.98,
    )
    plt.savefig(out_png, bbox_inches="tight")
    plt.close(fig)
    print(f"  ✔ Saved 4-panel comparison figure to {out_png}")


def main() -> None:
    open_csc = os.path.join(WSN_DIR, "simulation_factory_open_1000sqm.csc")
    walls_csc = os.path.join(WSN_DIR, "simulation_factory_walls_1000sqm.csc")

    build_mrm_csc(open_csc, "1000m2 Open Industrial Hall (40x25m - No Interior Walls)", OUTER_WALLS, seed=101)
    build_mrm_csc(walls_csc, "1000m2 Small Factory with Concrete Walls and Steel CNC Block (40x25m)", OUTER_WALLS + INTERIOR_OBSTACLES, seed=101)

    open_log = os.path.join(LOG_DIR, "factory_open_1000sqm.testlog")
    walls_log = os.path.join(LOG_DIR, "factory_walls_1000sqm.testlog")

    if "--plot-only" not in sys.argv:
        run_cooja_headless("simulation_factory_open_1000sqm.csc", open_log)
        run_cooja_headless("simulation_factory_walls_1000sqm.csc", walls_log)

    open_stats = parse_factory_log(open_log)
    wall_stats = parse_factory_log(walls_log)

    out_json = os.path.join(WORKSPACE, "experiments", "factory_1000sqm_results.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(
            {
                "open_hall_1000sqm": {k: v for k, v in open_stats.items() if k != "latencies_ms"},
                "walled_factory_1000sqm": {k: v for k, v in wall_stats.items() if k != "latencies_ms"},
            },
            f,
            indent=2,
            ensure_ascii=False,
        )

    out_png = os.path.join(WORKSPACE, "experiments", "factory_1000sqm_comparison.png")
    generate_comparison_figure(open_stats, wall_stats, out_png)

    # Also copy to Overleaf figures folders if user wants to include it
    for sub in ("overleaf_report", "overleaf_presentation"):
        dst_dir = os.path.join(WORKSPACE, sub, "figures")
        if os.path.isdir(dst_dir):
            shutil.copyfile(out_png, os.path.join(dst_dir, "fig4_factory_1000sqm.png"))

    print("\n================ SUMMARY ================")
    print(f"Open 1000m2 Hall   : TX={open_stats['total_tx']}, RX={open_stats['total_rx']}, PDR={open_stats['overall_pdr']*100:.2f}%, "
          f"Lat p50={open_stats['latency_p50_ms']} ms (p95={open_stats['latency_p95_ms']} ms)")
    print(f"Walled 1000m2 Plant: TX={wall_stats['total_tx']}, RX={wall_stats['total_rx']}, PDR={wall_stats['overall_pdr']*100:.2f}%, "
          f"Lat p50={wall_stats['latency_p50_ms']} ms (p95={wall_stats['latency_p95_ms']} ms)")


if __name__ == "__main__":
    main()
