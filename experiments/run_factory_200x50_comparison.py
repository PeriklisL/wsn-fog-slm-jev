"""
10,000 m^2 (200m x 50m) Large Factory WSN Experiment (28 Nodes, Cooja MRM Ray-Tracing).
Compares:
  1. wsn/simulation_factory_open_200x50.csc  (200m x 50m open industrial hall, 28 nodes, no interior walls)
  2. wsn/simulation_factory_walls_200x50.csc (200m x 50m compartmentalized plant, 28 nodes, concrete walls,
                                              1.0m firewalls, 1.0m metal cold-storage walls, steel CNC & press blocks,
                                              plus CAD floorplan background_image in Cooja MRM AreaViewer)
"""

import json
import math
import os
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
# 10,000 m^2 Industrial Plant Dimensions (200.0 m x 50.0 m = 10,000 m^2)
# ---------------------------------------------------------------------------
FACTORY_W = 200.0
FACTORY_H = 50.0

# 28 Mote Coordinates: id -> (x, y, role_label, zone_name)
# Note: (0,0) is top-left (North-West), (200,50) is bottom-right (South-East);
# Y = 25.0 is the Central AGV Logistics Spine Corridor spanning all 200m.
FACTORY_NODES: Dict[int, Tuple[float, float, str, str]] = {
    # Control Room & 5-Node Central AGV Corridor Relay Spine (Y = 25.0 m)
    1:  (12.0,  25.0, "Gateway / DODAG Root", "Control Room"),
    2:  (32.0,  25.0, "Spine Relay 1 (W)",    "Central AGV Corridor"),
    3:  (68.0,  25.0, "Spine Relay 2 (MW)",   "Central AGV Corridor"),
    4:  (104.0, 25.0, "Spine Relay 3 (C)",    "Central AGV Corridor"),
    5:  (140.0, 25.0, "Spine Relay 4 (ME)",   "Central AGV Corridor"),
    6:  (172.0, 25.0, "Spine Relay 5 (E)",    "Central AGV Corridor"),

    # North-West Hall: Raw Materials & Heavy Stamping (X: 0..60, Y: 0..20)
    7:  (12.0,  7.5,  "Raw Silo Sensor",      "Stamping & Raw Mat."),
    8:  (33.0,  15.5, "Stamping Door Node",   "Stamping & Raw Mat."),
    9:  (52.0,  5.0,  "Heavy Press B",        "Stamping (Shadowed)"),
    10: (33.0,  4.5,  "Press Feed Relay",     "Stamping & Raw Mat."),

    # North-Center Hall: Robotic Welding & Paint Shop (X: 60..130, Y: 0..20)
    11: (68.0,  15.0, "Welding Door Node",    "Welding & Paint"),
    12: (76.0,  5.5,  "Robotic Welder A",     "Welding & Paint"),
    13: (104.0, 15.5, "Paint Door Node",      "Welding & Paint"),
    14: (118.0, 5.5,  "Paint Curing Oven",    "Welding & Paint"),

    # North-East Hall: Metal-Clad Cold Storage Warehouse (X: 130..200, Y: 0..20)
    15: (172.0, 14.5, "Cold Airlock Node",    "Cold Warehouse"),
    16: (142.0, 13.5, "Cold Rack West",       "Cold Warehouse"),
    17: (192.0, 5.5,  "Deep Cold Corner NE",  "Cold Warehouse (181m)"),

    # South-West Hall: Precision 5-Axis CNC Machining (X: 0..80, Y: 30..50)
    18: (12.0,  43.0, "Metrology Lab",        "CNC Machining Hall"),
    19: (33.0,  35.5, "CNC West Door",        "CNC Machining Hall"),
    20: (50.0,  45.5, "5-Axis CNC Spindle",   "CNC Hall (Shadowed)"),
    21: (68.0,  35.5, "CNC East Door",        "CNC Machining Hall"),

    # South-Center Hall: Electronics & Packaging Assembly (X: 80..148, Y: 30..50)
    22: (104.0, 36.0, "Assembly Line A",      "Final Assembly"),
    23: (90.0,  45.0, "Conveyor Motor W",     "Final Assembly"),
    24: (140.0, 36.0, "Assembly Line B",      "Final Assembly"),
    25: (125.0, 45.5, "Packaging Robot",      "Final Assembly"),

    # South-East Hall: Heavy Firewall Boiler & Compressor Plant (X: 148..200, Y: 30..50)
    26: (172.0, 35.5, "Boiler Fire-Door",     "Boiler Plant (Firewall)"),
    27: (158.0, 45.0, "Steam Turbine",        "Boiler Plant (Firewall)"),
    28: (194.0, 46.0, "High-Press. Boiler SE","Boiler Plant (183m)"),
}

# Outer building perimeter walls (non-touching corners for MRM numerical stability)
OUTER_WALLS = [
    (0.0,   0.0,  200.0, 0.4,  "Outer Perimeter"),
    (0.0,   49.6, 200.0, 0.4,  "Outer Perimeter"),
    (0.0,   0.5,  0.4,   49.0, "Outer Perimeter"),
    (199.6, 0.5,  0.4,   49.0, "Outer Perimeter"),
]

# Interior Concrete Walls, 1.0m Firewalls, 1.0m Metal Cold-Walls, and Solid Steel Machinery
INTERIOR_OBSTACLES = [
    # Control Room (X: 0.5..25.0, Y: 16.0..34.0) with central doorway Y: 22.5..27.5
    (0.5,   16.0, 24.4, 0.6,  "Concrete Wall"),
    (0.5,   33.4, 24.4, 0.6,  "Concrete Wall"),
    (25.0,  16.7, 0.6,  5.8,  "Concrete Wall"),
    (25.0,  27.5, 0.6,  5.8,  "Concrete Wall"),

    # North Wing Transverse Walls (X=60, X=95 internal paint shield, X=130 metal cold wall)
    (60.0,  0.5,  0.6,  19.4, "Concrete Wall"),
    (95.0,  0.5,  0.6,  13.2, "Welding Partition"),
    (130.0, 0.5,  1.0,  19.0, "Metal Cold-Wall"),

    # North Corridor Wall (Y = 20.0) with doorways at X:[30..36], [65..71], [101..107], [169..175]
    (25.7,  20.0, 4.3,  0.6,  "Concrete Wall"),
    (36.0,  20.0, 23.9, 0.6,  "Concrete Wall"),
    (60.7,  20.0, 4.3,  0.6,  "Concrete Wall"),
    (71.0,  20.0, 30.0, 0.6,  "Concrete Wall"),
    (107.0, 20.0, 22.9, 0.6,  "Concrete Wall"),
    (131.1, 19.6, 37.9, 1.0,  "Metal Cold-Wall"),
    (175.0, 19.6, 24.5, 1.0,  "Metal Cold-Wall"),

    # South Wing Transverse Walls (X=80, X=148 1.0m Heavy Firewall)
    (80.0,  30.1, 0.6,  19.4, "Concrete Wall"),
    (148.0, 30.5, 1.0,  19.0, "Heavy Firewall"),

    # South Corridor Wall (Y = 29.4) with doorways at X:[30..36], [65..71], [101..107], [137..143], [169..175]
    (25.7,  29.4, 4.3,  0.6,  "Concrete Wall"),
    (36.0,  29.4, 29.0, 0.6,  "Concrete Wall"),
    (71.0,  29.4, 8.9,  0.6,  "Concrete Wall"),
    (80.7,  29.4, 20.3, 0.6,  "Concrete Wall"),
    (107.0, 29.4, 30.0, 0.6,  "Concrete Wall"),
    (143.0, 29.4, 4.9,  0.6,  "Concrete Wall"),
    (149.1, 29.4, 19.9, 1.0,  "Heavy Firewall"),
    (175.0, 29.4, 24.5, 1.0,  "Heavy Firewall"),

    # Corridor Fire-Bulkheads with 4.4m central AGV opening (Y: 22.8..27.2)
    (80.0,  20.7, 0.6,  2.1,  "Concrete Wall"),
    (80.0,  27.2, 0.6,  2.1,  "Concrete Wall"),
    (148.0, 20.7, 0.8,  2.1,  "Heavy Firewall"),
    (148.0, 27.2, 0.8,  2.1,  "Heavy Firewall"),

    # Solid Metallic Industrial Machinery Obstacles (Total RF Shadow Blocks)
    (38.0,  8.5,  8.5,  8.5,  "Steel Press Block"),
    (44.0,  33.5, 12.0, 7.5,  "Steel CNC Block"),
    (154.0, 3.5,  10.0, 4.5,  "Steel Storage Rack"),
]

# MRM Radio Parameters calibrated for 2.4 GHz IEEE 802.15.4 across 200m x 50m
# Free-space 1-hop limit ~ 105-115 m (so Open 200x50m Hall needs 1-2 hops, Walled Plant needs 1-7 hops!)
MRM_PARAMS = {
    "frequency": "2400.0",
    "tx_power": "0.0",
    "rx_sensitivity": "-92.5",
    "bg_noise_mean": "-100.0",
    "bg_noise_var": "1.5",
    "snr_threshold": "6.0",
    "system_gain_mean": "-11.5",
    "system_gain_var": "1.2",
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


def render_cooja_floorplan_png(out_png: str) -> None:
    """
    Renders a pixel-accurate 2000x500 px architectural floorplan PNG (0..200m x 0..50m,
    top-down Y axis matching Cooja Swing coordinates) for Cooja MRM AreaViewer background_image.
    """
    fig = plt.figure(figsize=(20.0, 5.0), dpi=100)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_xlim(0, FACTORY_W)
    ax.set_ylim(FACTORY_H, 0)  # Top-down Y=0..50 to match Cooja Swing coordinates!
    ax.axis("off")

    # Room colored zones
    zones = [
        (0.4,   16.0, 24.6, 18.0, "#dbeafe", (12.5, 25.0), "CONTROL &\nSERVER ROOM"),
        (25.0,  20.6, 174.6, 8.8, "#fef9c3", (112.0, 25.0), "ΚΕΝΤΡΙΚΟΣ ΔΙΑΔΡΟΜΟΣ AGV / LOGISTICS SPINE (200 m)"),
        (0.4,   0.4,  59.6, 19.6, "#f3f4f6", (19.0, 9.5),  "ΑΙΘΟΥΣΑ ΚΟΠΗΣ\n& ΠΡΕΣΩΝ"),
        (60.6,  0.4,  34.4, 19.6, "#ffedd5", (78.0, 10.0), "ΡΟΜΠΟΤΙΚΕΣ\nΣΥΓΚΟΛΛΗΣΕΙΣ"),
        (95.6,  0.4,  34.4, 19.6, "#ffedd5", (113.0, 10.0),"ΒΑΦΕΙΟ &\nΦΟΥΡΝΟΙ"),
        (131.0, 0.4,  68.6, 19.2, "#e0f2fe", (166.0, 11.5),"ΨΥΧΡΗ ΑΠΟΘΗΚΗ (METAL COLD STORAGE)"),
        (0.4,   30.0, 79.6, 19.6, "#ede9fe", (23.0, 44.0), "ΜΗΧΑΝΟΥΡΓΕΙΟ\n5-AXIS CNC"),
        (80.6,  30.0, 67.4, 19.6, "#dcfce7", (114.0, 40.5),"ΓΡΑΜΜΗ ΣΥΝΑΡΜΟΛΟΓΗΣΗΣ & ΣΥΣΚΕΥΑΣΙΑΣ"),
        (149.0, 30.4, 50.6, 19.2, "#fee2e2", (175.0, 40.5),"ΛΕΒΗΤΟΣΤΑΣΙΟ & ΣΤΡΟΒΙΛΟΙ (FIREWALL)"),
    ]
    for rx, ry, rw, rh, fc, (tx, ty), label in zones:
        ax.add_patch(patches.Rectangle((rx, ry), rw, rh, facecolor=fc, edgecolor="none", zorder=1))
        ax.text(tx, ty, label, fontsize=10.5, fontweight="bold",
                color="#374151", alpha=0.60, ha="center", va="center", zorder=2)

    # Subtle 10m engineering grid
    for gx in range(10, int(FACTORY_W), 10):
        ax.axvline(gx, color="#9ca3af", linestyle=":", linewidth=0.6, alpha=0.45, zorder=2)
    for gy in range(10, int(FACTORY_H), 10):
        ax.axhline(gy, color="#9ca3af", linestyle=":", linewidth=0.6, alpha=0.45, zorder=2)

    # Draw walls & steel blocks
    for ox, oy, ow, oh, kind in OUTER_WALLS + INTERIOR_OBSTACLES:
        if "Steel" in kind:
            ax.add_patch(patches.Rectangle((ox, oy), ow, oh, facecolor="#4b5563", edgecolor="#111827",
                                           linewidth=1.2, hatch="///", zorder=4))
            ax.text(ox + ow / 2, oy + oh / 2, kind.replace(" Block", "").replace(" Storage", ""), color="white",
                    fontsize=8.5, fontweight="bold", ha="center", va="center", zorder=5)
        elif kind in ("Heavy Firewall", "Metal Cold-Wall"):
            ax.add_patch(patches.Rectangle((ox, oy), ow, oh, facecolor="#7f1d1d" if "Firewall" in kind else "#0c4a6e",
                                           edgecolor="black", linewidth=0.8, zorder=4))
        else:
            ax.add_patch(patches.Rectangle((ox, oy), ow, oh, facecolor="#1f2937", edgecolor="black",
                                           linewidth=0.6, zorder=4))

    plt.savefig(out_png, dpi=100)
    plt.close(fig)
    print(f"  ✔ Rendered Cooja CAD floorplan background image: {out_png}")


def build_mrm_csc(
    filepath: str,
    title: str,
    obstacles: List[Tuple[float, float, float, float, str]],
    include_areaviewer: bool = False,
    floorplan_container_path: str = "/home/periklis/wsn-fog-slm-jev/wsn/factory_200x50_floorplan.png",
    seed: int = 101,
) -> None:
    """Writes Cooja .csc file for 28-node 200x50m MRM simulation."""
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

    areaviewer_block = ""
    if include_areaviewer:
        areaviewer_block = f"""  <plugin>
    org.contikios.mrm.AreaViewer
    <plugin_config>
      <selected mote="1" />
      <controls_visible>true</controls_visible>
      <zoom_x>5.4</zoom_x>
      <zoom_y>5.4</zoom_y>
      <pan_x>3.0</pan_x>
      <pan_y>4.0</pan_y>
      <show_background>true</show_background>
      <show_obstacles>true</show_obstacles>
      <show_channel>true</show_channel>
      <show_radios>true</show_radios>
      <show_arrow>true</show_arrow>
      <background_image>{floorplan_container_path}</background_image>
      <back_start_x>0.0</back_start_x>
      <back_start_y>0.0</back_start_y>
      <back_width>{FACTORY_W}</back_width>
      <back_height>{FACTORY_H}</back_height>
      <resolution>90</resolution>
    </plugin_config>
    <bounds x="1" y="385" height="440" width="1360" z="1" />
  </plugin>
"""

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
      <logoutput>80000</logoutput>
    </events>
    <motetype>
      org.contikios.cooja.contikimote.ContikiMoteType
      <description>Factory 200x50m CoAP Sensor Node</description>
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
      <viewport>4.2 0.0 0.0 4.2 25.0 35.0</viewport>
    </plugin_config>
    <bounds x="1" y="1" height="380" width="900" z="3" />
  </plugin>
  <plugin>
    org.contikios.cooja.plugins.LogListener
    <plugin_config>
      <filter>FOG_INPUT</filter>
      <formatted_time />
      <coloring />
    </plugin_config>
    <bounds x="905" y="1" height="380" width="456" z="2" />
  </plugin>
{areaviewer_block}  <plugin>
    org.contikios.cooja.plugins.ScriptRunner
    <plugin_config>
      <scriptfile>[CONFIG_DIR]/simulation_factory.js</scriptfile>
      <active>true</active>
    </plugin_config>
    <bounds x="1" y="830" height="220" width="1360" z="0" />
  </plugin>
</simconf>
"""
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(xml)


def run_cooja_headless(csc_filename: str, out_log: str) -> None:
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
    print(f"▶ Running Cooja MRM simulation (28 nodes, 200x50m): {csc_filename} ...")
    res = subprocess.run(cmd, cwd=WORKSPACE, capture_output=True, text=True)
    if res.returncode != 0:
        print("STDOUT:", res.stdout[-2000:])
        print("STDERR:", res.stderr[-2000:])
        raise RuntimeError(f"Cooja simulation {csc_filename} failed with code {res.returncode}")

    src_log = testlog_in_wsn if os.path.exists(testlog_in_wsn) else testlog_in_cooja
    shutil.copyfile(src_log, out_log)
    print(f"  ✔ Saved log to {out_log} ({os.path.getsize(out_log)} bytes)")


def parse_factory_log(log_path: str) -> Dict:
    tx_times: Dict[Tuple[int, int], float] = {}
    rx_times: Dict[Tuple[int, int], float] = {}
    tx_per_node = Counter()
    rx_per_node = Counter()
    hops_per_node: Dict[int, List[int]] = defaultdict(list)
    parent_votes: Dict[int, Counter] = defaultdict(Counter)
    parent_rssi_samples: Dict[int, List[int]] = defaultdict(list)
    parent_etx_samples: Dict[int, List[float]] = defaultdict(list)
    energy_last: Dict[int, Tuple[int, int]] = {}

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
                tx_times[k] = sim_us / 1000.0
                tx_per_node[int(nid)] += 1
            elif msg.startswith("MTR|RX|"):
                _, _, nid, seq = msg.split("|")
                k = (int(nid), int(seq))
                if k not in rx_times:
                    rx_times[k] = sim_us / 1000.0
                    rx_per_node[int(nid)] += 1
            elif msg.startswith("MTR|RF_RX|"):
                _, _, nid, seq, rssi, hops = msg.split("|")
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
    num_nodes = max(FACTORY_NODES.keys())
    for nid in range(2, num_nodes + 1):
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


def _segment_rect_intersection_len(x1: float, y1: float, x2: float, y2: float, rect: Tuple[float, float, float, float]) -> float:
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
    return (u2 - u1) * math.hypot(dx, dy)


def compute_direct_rssi_from_gw(px: float, py: float, obstacles: List[Tuple[float, float, float, float, str]]) -> float:
    gx, gy, _, _ = FACTORY_NODES[1]
    dist = max(0.5, math.hypot(px - gx, py - gy))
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
    """Renders 4-panel figure (top 2 wide floorplans 200x50m stacked, bottom 2 statistical panels)."""
    fig = plt.figure(figsize=(17.5, 13.5), dpi=300)
    gs = fig.add_gridspec(3, 2, height_ratios=[1.05, 1.05, 1.15], hspace=0.36, wspace=0.20)

    ax_open = fig.add_subplot(gs[0, :])
    ax_wall = fig.add_subplot(gs[1, :])
    ax_rssi = fig.add_subplot(gs[2, 0])
    ax_duty = fig.add_subplot(gs[2, 1])

    xs = np.linspace(0.6, FACTORY_W - 0.6, 260)
    ys = np.linspace(0.6, FACTORY_H - 0.6, 80)

    hop_palette = {
        1: "#2563eb",
        2: "#0891b2",
        3: "#d97706",
        4: "#ea580c",
        5: "#9333ea",
        6: "#db2777",
        7: "#991b1b",
    }

    for idx, (ax, title, stats, obst_list) in enumerate([
        (ax_open, "A. Ανοιχτό Βιομηχανικό Κτίριο 10.000 m² (200×50 m, 28 Κόμβοι — Χωρίς Εσωτερικούς Τοίχους)", open_stats, OUTER_WALLS),
        (ax_wall, "B. Διαμερισματοποιημένο Εργοστάσιο 10.000 m² (200×50 m, 28 Κόμβοι — Τοίχοι Σκυροδέματος, Firewalls & Μεταλλικές Μηχανές)", wall_stats, OUTER_WALLS + INTERIOR_OBSTACLES),
    ]):
        grid = np.zeros((len(ys), len(xs)))
        for iy, yv in enumerate(ys):
            for ix, xv in enumerate(xs):
                grid[iy, ix] = max(-118.0, min(-60.0, compute_direct_rssi_from_gw(xv, yv, obst_list)))

        im = ax.imshow(
            grid,
            extent=[0, FACTORY_W, FACTORY_H, 0],
            origin="upper",
            cmap="RdYlGn",
            vmin=-112,
            vmax=-64,
            alpha=0.82,
            aspect="equal",
        )
        cbar = fig.colorbar(im, ax=ax, fraction=0.014, pad=0.012)
        cbar.set_label("Άμεσο RSSI από N1 (dBm)", fontsize=8.5)

        for ox, oy, ow, oh, kind in obst_list:
            color = "#1f2937" if "Steel" not in kind else "#374151"
            hatch = "///" if "Steel" in kind else None
            ax.add_patch(patches.Rectangle((ox, oy), ow, oh, linewidth=0.8, edgecolor="black", facecolor=color, hatch=hatch, zorder=4))
            if "Steel" in kind:
                ax.text(ox + ow / 2, oy + oh / 2, kind.replace(" Block", "").replace(" Storage", ""),
                        color="white", fontsize=6.5, fontweight="bold", ha="center", va="center", zorder=5)

        if idx == 1:
            zone_labels = [
                (12.5, 30.2, "Control Room"),
                (19.5, 2.3,  "Αίθουσα Πρεσών"),
                (82.0, 2.3,  "Συγκολλήσεις & Βαφείο"),
                (165.0, 2.3, "Ψυχρή Αποθήκη (Metal Wall)"),
                (30.0, 47.6, "Μηχανουργείο 5-Axis CNC"),
                (108.0, 47.6,"Τελική Συναρμολόγηση"),
                (175.0, 47.6,"Λεβητοστάσιο (Firewall)"),
            ]
            for zx, zy, zt in zone_labels:
                ax.text(zx, zy, zt, fontsize=7.3, fontweight="bold", color="#111827",
                        bbox=dict(boxstyle="round,pad=0.16", facecolor="white", alpha=0.82, edgecolor="none"),
                        ha="center", va="center", zorder=6)

        # Draw measured RPL routing arrows
        for nid, ninfo in stats["nodes"].items():
            pid = ninfo["preferred_parent"]
            if pid in FACTORY_NODES:
                x1, y1, _, _ = FACTORY_NODES[nid]
                x2, y2, _, _ = FACTORY_NODES[pid]
                ax.annotate(
                    "",
                    xy=(x2, y2),
                    xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color="#1d4ed8", lw=1.25, alpha=0.86, shrinkA=5, shrinkB=5),
                    zorder=7,
                )

        # Draw 28 nodes colored by measured hop count
        for nid, (nx, ny, _, _) in FACTORY_NODES.items():
            if nid == 1:
                ax.scatter([nx], [ny], s=200, marker="*", facecolor="#dc2626", edgecolor="white", linewidth=1.2, zorder=9)
            else:
                h_int = max(1, min(7, int(round(stats["nodes"][nid]["hops"]))))
                ax.scatter([nx], [ny], s=85, marker="o", facecolor=hop_palette[h_int], edgecolor="white", linewidth=1.0, zorder=8)
            dy = 2.4 if ny < 7.0 else -2.1
            ax.text(nx, ny + dy, f"N{nid}", fontsize=7.0, fontweight="bold", ha="center", va="center",
                    color="black", bbox=dict(boxstyle="round,pad=0.10", facecolor="white", alpha=0.82, edgecolor="none"), zorder=10)

        hops_counter = Counter(int(round(v["hops"])) for v in stats["nodes"].values() if v["hops"] > 0)
        hop_str = ", ".join(f"{h}-hop: {c}" for h, c in sorted(hops_counter.items()))
        ax.set_title(
            f"{title}\nPDR = {stats['overall_pdr']*100:.1f}% | Καθυστέρηση p50 = {stats['latency_p50_ms']:.1f} ms (p95 = {stats['latency_p95_ms']:.1f} ms) | Κατανομή Αλμάτων: [{hop_str}]",
            fontsize=10.2,
            fontweight="bold",
        )
        ax.set_xlabel("Μήκος Εργοστασίου X (0 – 200 m)", fontsize=8.8)
        ax.set_ylabel("Πλάτος Y (0 – 50 m)", fontsize=8.8)
        ax.set_xlim(0, FACTORY_W)
        ax.set_ylim(FACTORY_H, 0)

    # Panel C: RSSI vs Distance (0 to 190 m)
    node_ids = sorted(n for n in FACTORY_NODES if n != 1)
    dists = [open_stats["nodes"][n]["dist_to_gw_m"] for n in node_ids]
    direct_open = [compute_direct_rssi_from_gw(FACTORY_NODES[n][0], FACTORY_NODES[n][1], OUTER_WALLS) for n in node_ids]
    direct_walls = [max(-185.0, compute_direct_rssi_from_gw(FACTORY_NODES[n][0], FACTORY_NODES[n][1], OUTER_WALLS + INTERIOR_OBSTACLES)) for n in node_ids]
    rpl_link_walls = [wall_stats["nodes"][n]["parent_rssi_dbm"] for n in node_ids]

    ax_rssi.scatter(dists, direct_open, color="#16a34a", s=50, label="Άμεσο Σήμα από N1 (Ανοιχτό 200×50 m — FSPL)", zorder=4)
    ax_rssi.scatter(dists, direct_walls, color="#dc2626", marker="x", s=55, linewidths=1.8, label="Άμεσο Σήμα από N1 (Με Τοίχους & Μηχανές — Σκίαση)", zorder=4)
    ax_rssi.scatter(dists, rpl_link_walls, color="#2563eb", marker="^", s=52, label="Πραγματικό RSSI Ζεύξης Γονέα RPL (Multi-Hop μέσω Διαδρόμου)", zorder=5)

    for i, nid in enumerate(node_ids):
        if nid in (2, 6, 9, 17, 20, 28):
            ax_rssi.annotate(f"N{nid}", (dists[i], direct_walls[i]), textcoords="offset points", xytext=(3, -8), fontsize=7.0, color="#991b1b", fontweight="bold")
            ax_rssi.annotate(f"N{nid}", (dists[i], rpl_link_walls[i]), textcoords="offset points", xytext=(3, 4), fontsize=7.0, color="#1e40af")

    ax_rssi.axhline(-92.5, color="#6b7280", linestyle="--", linewidth=1.2, label="Κατώφλι Ευαισθησίας Δέκτη (-92.5 dBm — όριο ~112 m σε ανοιχτό χώρο)")
    ax_rssi.set_title("C. Εξασθένηση Σήματος (RSSI) σε Αποστάσεις 15–185 m (Με & Χωρίς Τοίχους)", fontsize=10.2, fontweight="bold")
    ax_rssi.set_xlabel("Ευκλείδεια Απόσταση από Πύλη N1 (m)")
    ax_rssi.set_ylabel("Ισχύς Λαμβανόμενου Σήματος RSSI (dBm)")
    ax_rssi.set_ylim(-195, -52)
    ax_rssi.grid(True, linestyle=":", alpha=0.5)
    ax_rssi.legend(loc="upper center", ncol=1, fontsize=7.3, framealpha=0.94)

    # Panel D: Energest Radio TX Duty Cycle & Hop Redistribution across all 27 sensors
    x_pos = np.arange(len(node_ids))
    width = 0.40
    duty_open = [open_stats["nodes"][n]["tx_duty_pct"] for n in node_ids]
    duty_walls = [wall_stats["nodes"][n]["tx_duty_pct"] for n in node_ids]
    hops_walls = [int(round(wall_stats["nodes"][n]["hops"])) for n in node_ids]

    ax_duty.bar(x_pos - width / 2, duty_open, width, label="Ανοιχτό 200×50 m (1–2 Hops λόγω απόστασης)", color="#86efac", edgecolor="#15803d")
    bars2 = ax_duty.bar(x_pos + width / 2, duty_walls, width, label="Εργοστάσιο 200×50 m με Τοίχους (Multi-Hop Spine)", color="#f97316", edgecolor="#9a3412")

    for bx, hval in zip(bars2, hops_walls):
        if hval > 0:
            ax_duty.text(bx.get_x() + bx.get_width() / 2, bx.get_height() + 0.02, f"{hval}h",
                         ha="center", va="bottom", fontsize=6.6, fontweight="bold", color="#7c2d12")

    ax_duty.set_xticks(x_pos)
    ax_duty.set_xticklabels([f"N{n}" for n in node_ids], fontsize=7.2, rotation=45)
    ax_duty.set_title("D. Ανακατανομή Ενέργειας Εκπομπής (Energest TX %) & Αλμάτων (N2–N6 = Κόμβοι Διαδρόμου)", fontsize=10.2, fontweight="bold")
    ax_duty.set_xlabel("27 Κόμβοι Αισθητήρων & Αναμετάδοσης (πάνω από τις μπάρες: αριθμός αλμάτων 'Xh')")
    ax_duty.set_ylabel("Energest Radio TX Duty Cycle (%)")
    ax_duty.set_ylim(0, max(max(duty_walls, default=0.5) * 1.22, 0.5))
    ax_duty.grid(True, axis="y", linestyle=":", alpha=0.5)
    ax_duty.legend(loc="upper right", fontsize=8.0)

    fig.suptitle(
        "Βιομηχανικό Εργοστάσιο 10.000 m² (200×50 m, 28 Κόμβοι) στο Cooja MRM: Επίδραση Τοίχων & Αποστάσεων στη Λήψη Σήματος και τη Δρομολόγηση RPL",
        fontsize=12.5,
        fontweight="bold",
        y=0.985,
    )
    plt.savefig(out_png, bbox_inches="tight")
    plt.close(fig)
    print(f"  ✔ Saved 4-panel 200x50m comparison figure to {out_png}")


def main() -> None:
    floorplan_png = os.path.join(WSN_DIR, "factory_200x50_floorplan.png")
    render_cooja_floorplan_png(floorplan_png)

    open_csc = os.path.join(WSN_DIR, "simulation_factory_open_200x50.csc")
    walls_csc = os.path.join(WSN_DIR, "simulation_factory_walls_200x50.csc")

    open_log = os.path.join(LOG_DIR, "factory_open_200x50.testlog")
    walls_log = os.path.join(LOG_DIR, "factory_walls_200x50.testlog")

    if "--plot-only" not in sys.argv:
        # First build headless-safe .csc (without GUI-only AreaViewer) to run --no-gui batch benchmarks
        build_mrm_csc(open_csc, "10000m2 Open Industrial Hall (200x50m - 28 Nodes - No Interior Walls)", OUTER_WALLS, include_areaviewer=False, seed=101)
        build_mrm_csc(walls_csc, "10000m2 Factory with Concrete Walls and Steel Machinery (200x50m - 28 Nodes)", OUTER_WALLS + INTERIOR_OBSTACLES, include_areaviewer=False, seed=101)

        run_cooja_headless("simulation_factory_open_200x50.csc", open_log)
        run_cooja_headless("simulation_factory_walls_200x50.csc", walls_log)

    # Now enrich the .csc files with Cooja MRM AreaViewer + background_image floorplan for live Cooja GUI!
    build_mrm_csc(open_csc, "10000m2 Open Industrial Hall (200x50m - 28 Nodes - No Interior Walls)", OUTER_WALLS, include_areaviewer=True, seed=101)
    build_mrm_csc(walls_csc, "10000m2 Factory with Concrete Walls and Steel Machinery (200x50m - 28 Nodes)", OUTER_WALLS + INTERIOR_OBSTACLES, include_areaviewer=True, seed=101)

    open_stats = parse_factory_log(open_log)
    wall_stats = parse_factory_log(walls_log)

    out_json = os.path.join(WORKSPACE, "experiments", "factory_200x50_results.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(
            {
                "open_hall_200x50": {k: v for k, v in open_stats.items() if k != "latencies_ms"},
                "walled_factory_200x50": {k: v for k, v in wall_stats.items() if k != "latencies_ms"},
            },
            f,
            indent=2,
            ensure_ascii=False,
        )

    out_png = os.path.join(WORKSPACE, "experiments", "factory_200x50_comparison.png")
    generate_comparison_figure(open_stats, wall_stats, out_png)

    for sub in ("overleaf_report", "overleaf_presentation"):
        dst_dir = os.path.join(WORKSPACE, sub, "figures")
        if os.path.isdir(dst_dir):
            shutil.copyfile(out_png, os.path.join(dst_dir, "fig4_factory_200x50.png"))

    print("\n================ 200x50m (28 NODES) SUMMARY ================")
    print(f"Open 200x50m Hall   : TX={open_stats['total_tx']}, RX={open_stats['total_rx']}, PDR={open_stats['overall_pdr']*100:.2f}%, "
          f"Lat p50={open_stats['latency_p50_ms']} ms (p95={open_stats['latency_p95_ms']} ms)")
    print(f"Walled 200x50m Plant: TX={wall_stats['total_tx']}, RX={wall_stats['total_rx']}, PDR={wall_stats['overall_pdr']*100:.2f}%, "
          f"Lat p50={wall_stats['latency_p50_ms']} ms (p95={wall_stats['latency_p95_ms']} ms)")


if __name__ == "__main__":
    main()
