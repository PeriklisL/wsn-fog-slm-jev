"""
56,000 m^2 (350m x 160m) Expanded Factory & Outdoor Smart Site WSN Experiment (80 Nodes, Cooja MRM).
Uses the architectural site plan wsn/Gemini_Generated_Image_6ed83162afbbe148.jpeg:
  - Indoor Factory Building (250m x 80m + New Logistics & Loading Wing) with Fog Gateway N1 inside Control & Server Room
  - +30% Obstacle Signal Strength Loss (obstacle_attenuation = -18.2 dB/m, rt_refrac_coefficient = -8.45 dB)
  - 80 Sensor & IoT Motes (42 Indoor Industrial Motes + 38 Outdoor Open-Field IoT Motes:
    Car Park EV Fast/AC Chargers, Smart Parking Occupancy/Solar/Weather IoT, Main Gate ANPR/RFID/Weighbridge,
    Truck Loading Yard Reefer/e-Truck/BESS Sensors, and Perimeter Smart Streetlight Poles)
  - Expanded Fog JEV Cache Capacity (K = 16 vs K = 8)
  - Explicit Indoor (Walled) vs. Outdoor (Open-Field) Signal Strength (RSSI) & RPL Multi-Hop Analysis
"""

import json
import math
from xml.sax.saxutils import escape as xml_escape
import os
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from typing import Any, Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
from PIL import Image

WORKSPACE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, WORKSPACE)

WSN_DIR = os.path.join(WORKSPACE, "wsn")
LOG_DIR = os.path.join(WORKSPACE, "experiments", "logs")
STUDIO_ASSETS_DIR = os.path.join(WORKSPACE, "studio", "assets")
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(STUDIO_ASSETS_DIR, exist_ok=True)

# ---------------------------------------------------------------------------
# Expanded Factory Site Dimensions: 350.0 m x 160.0 m (56,000 m^2)
# Pixel-calibrated to wsn/Gemini_Generated_Image_6ed83162afbbe148.jpeg (2720 x 1530 px):
#   Site Fence X_px: [172 .. 2548] -> [0.0 .. 350.0 m]
#   Site Fence Y_px: [195 .. 1368] -> [0.0 .. 160.0 m]
# ---------------------------------------------------------------------------
SITE_W = 350.0
SITE_H = 160.0

FLOORPLAN_JPEG_NAME = "Gemini_Generated_Image_6ed83162afbbe148.jpeg"
# Exact Cooja AreaViewer background_image coordinate transform so full JPEG aligns 1:1 with (0..350, 0..160)
BACK_START_X = round(-172.0 / 2376.0 * SITE_W, 2)   # -25.34 m
BACK_START_Y = round(-195.0 / 1173.0 * SITE_H, 2)   # -26.60 m
BACK_WIDTH = round(2720.0 / 2376.0 * SITE_W, 2)     # 400.67 m
BACK_HEIGHT = round(1530.0 / 1173.0 * SITE_H, 2)    # 208.70 m

# 80 Mote Coordinates: id -> (x, y, role_label, zone_name, domain)
# domain in {"indoor", "outdoor_ev", "outdoor_iot"}
SITE_NODES: Dict[int, Tuple[float, float, str, str, str]] = {
    # --- 1. INDOOR: Control & Server Room (Fog Node & Gateway N1 kept INSIDE!) ---
    1:  (48.0,  64.8, "Gateway / DODAG Root (Indoor Fog)", "Control & Server Room", "indoor"),
    2:  (34.0,  60.4, "West Exterior Door Bridge",         "Control & Server Room", "indoor"),
    3:  (58.5,  55.8, "Server Rack Thermal Sensor",        "Control & Server Room", "indoor"),

    # --- 2. INDOOR: Central AGV / Logistics Spine Corridor (250 m) ---
    4:  (74.0,  64.2, "AGV Spine Relay 1 (W)",             "AGV Logistics Spine",   "indoor"),
    5:  (102.0, 64.2, "AGV Fast-Charge Pad W",             "AGV Logistics Spine",   "indoor"),
    6:  (119.0, 64.2, "AGV Spine Relay 2 (MW)",            "AGV Logistics Spine",   "indoor"),
    7:  (163.5, 64.2, "AGV Spine Relay 3 (C)",             "AGV Logistics Spine",   "indoor"),
    8:  (207.0, 64.2, "AGV Spine Relay 4 (ME)",            "AGV Logistics Spine",   "indoor"),
    9:  (247.5, 64.2, "AGV Spine Relay 5 (E)",             "AGV Logistics Spine",   "indoor"),
    10: (276.0, 62.5, "East Wing Spine Bridge",            "AGV Logistics Spine",   "indoor"),

    # --- 3. INDOOR: Stamping & Presses Hall (X: 31.2..108.7, Y: 26.9..56.6) ---
    11: (74.0,  52.5, "Stamping Door Relay",               "Stamping & Presses",    "indoor"),
    12: (45.0,  36.0, "Fiber Laser Cutter A",              "Stamping & Presses",    "indoor"),
    13: (68.0,  34.0, "Hydraulic Press A",                 "Stamping & Presses",    "indoor"),
    14: (99.1,  29.0, "North Stamping Door Bridge",        "Stamping & Presses",    "indoor"),
    15: (99.5,  47.0, "Heavy Press B (Steel-Shadowed)",    "Stamping & Presses",    "indoor"),

    # --- 4. INDOOR: Robotic Welding Hall (X: 108.7..152.2, Y: 26.9..56.6) ---
    16: (119.0, 52.5, "Welding Door Relay",                "Robotic Welding",       "indoor"),
    17: (118.0, 35.0, "Robotic Welder Cell 1",             "Robotic Welding",       "indoor"),
    18: (138.0, 35.0, "Robotic Welder Cell 2",             "Robotic Welding",       "indoor"),
    19: (142.0, 48.5, "Weld Fume Extractor",               "Robotic Welding",       "indoor"),

    # --- 5. INDOOR: Paint & Curing Ovens Hall (X: 152.2..194.2, Y: 26.9..56.6) ---
    20: (163.5, 52.5, "Paint Shop Door Relay",             "Paint & Ovens",         "indoor"),
    21: (162.0, 36.0, "Electrostatic Coat Booth",          "Paint & Ovens",         "indoor"),
    22: (184.5, 29.0, "North Oven Door Bridge",            "Paint & Ovens",         "indoor"),
    23: (184.0, 46.5, "Curing Oven Thermal",               "Paint & Ovens",         "indoor"),

    # --- 6. INDOOR: Metal Cold Storage Warehouse (X: 194.2..282.2, Y: 26.9..56.3) ---
    24: (247.5, 51.5, "Cold Airlock Relay",                "Metal Cold Storage",    "indoor"),
    25: (206.0, 46.0, "Chiller Compressor W",              "Metal Cold Storage",    "indoor"),
    26: (212.0, 34.5, "Cryo Rack West",                    "Metal Cold Storage",    "indoor"),
    27: (256.0, 34.5, "Cold Rack East",                    "Metal Cold Storage",    "indoor"),
    28: (275.0, 33.0, "Deep Cold Corner NE",               "Metal Cold Storage",    "indoor"),

    # --- 7. INDOOR: 5-Axis CNC Machining Hall (X: 31.2..132.9, Y: 71.6..103.4) ---
    29: (74.0,  76.0, "CNC West Door Relay",               "5-Axis CNC Hall",       "indoor"),
    30: (119.0, 76.0, "CNC East Door Relay",               "5-Axis CNC Hall",       "indoor"),
    31: (44.0,  91.0, "CMM Metrology Lab",                 "5-Axis CNC Hall",       "indoor"),
    32: (63.8,  100.5,"South CNC Door Bridge",             "5-Axis CNC Hall",       "indoor"),
    33: (96.5,  95.5, "5-Axis CNC Spindle (Shadowed)",     "5-Axis CNC Hall",       "indoor"),

    # --- 8. INDOOR: Final Assembly & Packaging (X: 132.9..217.4, Y: 71.6..103.4) ---
    34: (163.8, 76.0, "Assembly West Door Relay",          "Assembly & Packaging",  "indoor"),
    35: (207.0, 76.0, "Assembly East Door Relay",          "Assembly & Packaging",  "indoor"),
    36: (148.0, 92.0, "Conveyor Drive Motor",              "Assembly & Packaging",  "indoor"),
    37: (174.6, 100.5,"South Assembly Door Bridge",        "Assembly & Packaging",  "indoor"),

    # --- 9. INDOOR: Boiler & Turbine Plant (1.0m Heavy Firewall, X: 217.4..282.2, Y: 71.6..103.4) ---
    38: (247.8, 76.5, "Boiler Fire-Door Relay",            "Boiler Plant (Firewall)","indoor"),
    39: (228.0, 92.0, "Steam Turbine Vibration",           "Boiler Plant (Firewall)","indoor"),
    40: (272.0, 95.0, "High-Pressure Boiler SE",           "Boiler Plant (Firewall)","indoor"),

    # --- 10. INDOOR: New Logistics & Loading Wing (X: 282.9..325.3, Y: 46.0..88.7) ---
    41: (299.0, 62.5, "Automated Wing Palletizer",         "New Logistics Wing",    "indoor"),
    42: (299.0, 85.5, "Loading Wing Dock Bridge",          "New Logistics Wing",    "indoor"),

    # --- 11. OUTDOOR OPEN-FIELD: Car Park EV Chargers & Smart Parking IoT (18 Nodes) ---
    43: (63.8,  110.0,"Outdoor Car-Park Gateway Relay",    "Car Park (Open Field)", "outdoor_iot"),
    44: (120.5, 128.5,"EV Fast Charger 1 (150kW DC)",      "Car Park EV Chargers",  "outdoor_ev"),
    45: (120.5, 136.5,"EV Fast Charger 2 (150kW DC)",      "Car Park EV Chargers",  "outdoor_ev"),
    46: (129.5, 128.5,"EV Accessible Charger 3",           "Car Park EV Chargers",  "outdoor_ev"),
    47: (129.5, 136.5,"EV Accessible Charger 4",           "Car Park EV Chargers",  "outdoor_ev"),
    48: (108.0, 128.5,"EV AC Charger 5 (22kW)",            "Car Park EV Chargers",  "outdoor_ev"),
    49: (108.0, 136.5,"EV AC Charger 6 (22kW)",            "Car Park EV Chargers",  "outdoor_ev"),
    50: (96.0,  128.5,"EV AC Charger 7 (22kW)",            "Car Park EV Chargers",  "outdoor_ev"),
    51: (96.0,  136.5,"EV Fleet V2G Charger 8",            "Car Park EV Chargers",  "outdoor_ev"),
    52: (114.0, 121.0,"EV Smart Transformer & Meter",      "Car Park EV Chargers",  "outdoor_ev"),
    53: (46.0,  128.5,"Parking Bay A1 Occupancy IoT",      "Car Park (Open Field)", "outdoor_iot"),
    54: (62.0,  128.5,"Parking Bay A2 Occupancy IoT",      "Car Park (Open Field)", "outdoor_iot"),
    55: (78.0,  128.5,"Parking Bay A3 Occupancy IoT",      "Car Park (Open Field)", "outdoor_iot"),
    56: (35.0,  141.0,"Parking West Access Sensor",        "Car Park (Open Field)", "outdoor_iot"),
    57: (54.0,  149.0,"Parking South B1 Occupancy IoT",    "Car Park (Open Field)", "outdoor_iot"),
    58: (78.0,  149.0,"Parking South B2 Occupancy IoT",    "Car Park (Open Field)", "outdoor_iot"),
    59: (104.0, 149.0,"Solar Carport Inverter IoT",        "Car Park (Open Field)", "outdoor_iot"),
    60: (136.0, 149.0,"Car Park Air-Quality & PM2.5 IoT",  "Car Park (Open Field)", "outdoor_iot"),

    # --- 12. OUTDOOR OPEN-FIELD: Main Gate & Security IoT (5 Nodes) ---
    61: (174.6, 110.0,"Central Courtyard Relay",           "Main Gate (Open Field)","outdoor_iot"),
    62: (163.0, 132.0,"Inbound ANPR Camera & Radar",       "Main Gate & Security",  "outdoor_iot"),
    63: (184.0, 132.0,"Outbound RFID Barrier IoT",         "Main Gate & Security",  "outdoor_iot"),
    64: (173.5, 153.5,"Main Gate Truck Weighbridge",       "Main Gate & Security",  "outdoor_iot"),
    65: (188.5, 151.0,"Security Guardhouse IoT Hub",       "Main Gate & Security",  "outdoor_iot"),

    # --- 13. OUTDOOR OPEN-FIELD: Truck Loading Yard & Cold-Chain Fleet IoT (9 Nodes) ---
    66: (247.8, 110.0,"South Loading Yard Relay",          "Loading Yard (Open)",   "outdoor_iot"),
    67: (290.2, 99.0, "Dock Bay 1 Reefer Truck IoT",       "Truck Loading Yard",    "outdoor_iot"),
    68: (299.0, 99.0, "Dock Bay 2 Freight Leveler IoT",    "Truck Loading Yard",    "outdoor_iot"),
    69: (307.8, 99.0, "Dock Bay 3 Trailer Temp IoT",       "Truck Loading Yard",    "outdoor_iot"),
    70: (238.0, 130.0,"Yard Apron Acoustic & Dust IoT",    "Truck Loading Yard",    "outdoor_iot"),
    71: (272.0, 128.0,"e-Truck Megawatt Charger",          "Truck Loading Yard",    "outdoor_iot"),
    72: (268.0, 148.0,"Yard Smart Floodlight Mast",        "Truck Loading Yard",    "outdoor_iot"),
    73: (290.0, 145.0,"Parked Reefer Cold-Chain IoT",      "Truck Loading Yard",    "outdoor_iot"),
    74: (322.0, 147.0,"BESS Grid Battery Container",       "Truck Loading Yard",    "outdoor_iot"),

    # --- 14. OUTDOOR OPEN-FIELD: Perimeter Road Smart Poles & Weather IoT (6 Nodes) ---
    75: (14.0,  60.4, "West Perimeter Smart Pole",         "Perimeter Open Field",  "outdoor_iot"),
    76: (14.0,  124.0,"SW Perimeter Streetlight IoT",      "Perimeter Open Field",  "outdoor_iot"),
    77: (78.0,  12.0, "NW Perimeter Weather Mast",         "Perimeter Open Field",  "outdoor_iot"),
    78: (184.5, 12.0, "North Perimeter Solar Mast",        "Perimeter Open Field",  "outdoor_iot"),
    79: (255.0, 12.0, "NE Perimeter Air & Wind IoT",       "Perimeter Open Field",  "outdoor_iot"),
    80: (338.0, 98.0, "East Perimeter Logistics Mast",     "Perimeter Open Field",  "outdoor_iot"),
}

assert len(SITE_NODES) == 80, f"Expected 80 nodes, found {len(SITE_NODES)}"

# Outer site chain-link perimeter fence (350m x 160m) with Main Gate opening at X:[161..186]
SITE_PERIMETER = [
    (0.0,   0.0,   350.0, 0.40, "Outer Perimeter"),
    (0.0,   159.6, 161.0, 0.40, "Outer Perimeter"),
    (186.0, 159.6, 164.0, 0.40, "Outer Perimeter"),
    (0.0,   0.5,   0.40,  159.0,"Outer Perimeter"),
    (349.6, 0.5,   0.40,  159.0,"Outer Perimeter"),
]

# Factory Building Exterior Concrete Walls, Interior Compartment Walls, 1.0m Firewalls,
# 1.0m Metal Cold-Storage Walls, Solid Steel Machinery Blocks, and Security Booth
# (Non-touching corners for Cooja MRM 2D Liang-Barsky / ray-tracer numerical stability)
BUILDING_WALLS_AND_OBSTACLES = [
    # --- Building Exterior Concrete Walls (separating Indoor Walled Plant from Outdoor Open Field!) ---
    # West Building Wall (X = 31.2) with Control Room West doorway Y:[57.5..63.2]
    (31.2,  27.7,  0.65, 29.8,  "Building Exterior Wall"),
    (31.2,  63.2,  0.65, 39.4,  "Building Exterior Wall"),

    # North Building Wall (Y = 26.9) with doorways X:[95.5..102.8] and X:[180.9..188.3]
    (31.2,  26.9,  64.3, 0.65,  "Building Exterior Wall"),
    (102.8, 26.9,  78.1, 0.65,  "Building Exterior Wall"),
    (188.3, 26.9,  94.5, 0.65,  "Building Exterior Wall"),

    # South Building Wall (Y = 103.4) with doorways X:[60.1..67.5], X:[169.8..179.4], X:[243.5..251.8]
    (31.2,  103.4, 28.9, 0.65,  "Building Exterior Wall"),
    (67.5,  103.4, 102.3,0.65,  "Building Exterior Wall"),
    (179.4, 103.4, 64.1, 0.65,  "Building Exterior Wall"),
    (251.8, 103.4, 31.0, 0.65,  "Building Exterior Wall"),

    # Main Building East Wall (X = 282.2) with AGV Spine -> New Wing doorway Y:[58.2..66.8]
    (282.2, 27.7,  0.75, 30.5,  "Metal Cold-Wall"),
    (282.2, 66.8,  0.75, 36.4,  "Heavy Firewall"),

    # New Logistics & Loading Wing Exterior Walls (X: 283.1..326.0, Y: 46.0..88.7)
    (283.1, 46.0,  42.9, 0.65,  "Building Exterior Wall"),
    (325.35,46.8,  0.65, 41.1,  "Building Exterior Wall"),
    # South Loading Dock Wall (Y = 88.7) with 3 Truck Dock Bay Doors X:[287.5..293.0], [296.2..301.8], [305.0..310.5]
    (283.1, 88.7,  4.4,  0.65,  "Building Exterior Wall"),
    (293.0, 88.7,  3.2,  0.65,  "Building Exterior Wall"),
    (301.8, 88.7,  3.2,  0.65,  "Building Exterior Wall"),
    (310.5, 88.7,  14.7, 0.65,  "Building Exterior Wall"),

    # --- Control & Server Room Interior Walls (X: 32.0..64.8, Y: 52.0..77.8; doorway Y:[60.0..68.2]) ---
    (32.0,  52.0,  32.6, 0.60,  "Concrete Wall"),
    (32.0,  77.2,  32.6, 0.60,  "Concrete Wall"),
    (64.8,  52.8,  0.60, 7.2,   "Concrete Wall"),
    (64.8,  68.2,  0.60, 8.8,   "Concrete Wall"),

    # --- North Wing Transverse Walls ---
    (108.7, 27.7,  0.60, 28.7,  "Concrete Wall"),
    (152.2, 27.7,  0.60, 22.3,  "Welding Partition"),
    (194.2, 27.7,  1.00, 28.4,  "Metal Cold-Wall"),

    # --- North AGV Corridor Wall (Y = 56.6) with doorways X:[70.4..77.8], [115.3..122.7], [159.5..166.9], [243.5..250.9] ---
    (65.6,  56.6,  4.8,  0.60,  "Concrete Wall"),
    (77.8,  56.6,  30.7, 0.60,  "Concrete Wall"),
    (109.5, 56.6,  5.8,  0.60,  "Concrete Wall"),
    (122.7, 56.6,  36.8, 0.60,  "Concrete Wall"),
    (166.9, 56.6,  27.1, 0.60,  "Concrete Wall"),
    (195.4, 56.3,  48.1, 1.00,  "Metal Cold-Wall"),
    (250.9, 56.3,  31.1, 1.00,  "Metal Cold-Wall"),

    # --- South Wing Transverse Walls ---
    (132.9, 72.4,  0.60, 30.8,  "Concrete Wall"),
    (217.4, 72.8,  1.00, 30.4,  "Heavy Firewall"),

    # --- South AGV Corridor Wall (Y = 71.6) with doorways X:[70.4..77.8], [115.3..122.7], [160.3..167.6], [203.7..211.1], [244.2..251.6] ---
    (65.6,  71.6,  4.8,  0.60,  "Concrete Wall"),
    (77.8,  71.6,  37.5, 0.60,  "Concrete Wall"),
    (122.7, 71.6,  10.0, 0.60,  "Concrete Wall"),
    (133.7, 71.6,  26.6, 0.60,  "Concrete Wall"),
    (167.6, 71.6,  36.1, 0.60,  "Concrete Wall"),
    (211.1, 71.6,  6.1,  0.60,  "Concrete Wall"),
    (218.6, 71.5,  25.6, 1.00,  "Heavy Firewall"),
    (251.6, 71.5,  30.4, 1.00,  "Heavy Firewall"),

    # --- Corridor Fire-Bulkhead Stubs at X = 217.4 (central AGV opening Y: 59.5..68.9) ---
    (217.4, 57.5,  0.80, 2.0,   "Heavy Firewall"),
    (217.4, 68.9,  0.80, 2.4,   "Heavy Firewall"),

    # --- Solid Steel Machinery Blocks Inside Factory (Total RF Shadow Obstacles) ---
    (79.5,  40.2,  12.7, 12.3,  "Steel Press Block"),
    (88.4,  77.3,  15.6, 11.0,  "Steel CNC Block"),
    (223.9, 32.3,  14.1, 6.3,   "Steel Storage Rack"),

    # --- Small Outdoor Security Guardhouse Structure at Main Gate ---
    (190.5, 150.0, 9.0,  8.2,   "Concrete Wall"),
]

# MRM Radio Parameters (2.4 GHz IEEE 802.15.4 +3 dBm industrial mote with +30% obstacle attenuation!)
#   obstacle_attenuation: -14.0 * 1.30 = -18.2 dB/m
#   rt_refrac_coefficient: -6.5 * 1.30 = -8.45 dB
#   rt_reflec_coefficient: -5.0 * 1.30 = -6.5 dB
# Free-space 1-hop open-field range ~ 177 m (covers Car Park, EV Chargers & Yard smoothly once outside),
# whereas a single concrete wall (-20.3 dB) slashes range to ~17 m and 2 walls (-40.6 dB) to < 1.7 m!
MRM_PARAMS = {
    "frequency": "2400.0",
    "tx_power": "3.0",
    "rx_sensitivity": "-92.5",
    "bg_noise_mean": "-100.0",
    "bg_noise_var": "1.5",
    "snr_threshold": "6.0",
    "system_gain_mean": "-10.5",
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


def prepare_studio_cropped_floorplan() -> str:
    """Crops the exact 350x160m fenced site from Gemini_Generated_Image_6ed83162afbbe148.jpeg for Studio 2D overlay."""
    src_jpg = os.path.join(WSN_DIR, FLOORPLAN_JPEG_NAME)
    dst_jpg = os.path.join(STUDIO_ASSETS_DIR, "factory_site_350x160_crop.jpg")
    if os.path.exists(src_jpg):
        im = Image.open(src_jpg).convert("RGB")
        cropped = im.crop((172, 195, 2548, 1368)).resize((1750, 800), Image.Resampling.LANCZOS)
        cropped.save(dst_jpg, quality=88, optimize=True)
        print(f"  ✔ Prepared cropped 350x160m Studio floorplan asset: {dst_jpg}")
    return dst_jpg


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


def compute_pair_rssi(x1: float, y1: float, x2: float, y2: float, obstacles: List[Tuple[float, float, float, float, str]]) -> float:
    dist = max(0.5, math.hypot(x2 - x1, y2 - y1))
    fspl = -40.044 - 20.0 * math.log10(dist) + float(MRM_PARAMS["system_gain_mean"])
    wall_loss = 0.0
    refrac = float(MRM_PARAMS["rt_refrac_coefficient"])
    atten = float(MRM_PARAMS["obstacle_attenuation"])
    for ox, oy, ow, oh, kind in obstacles:
        if kind == "Outer Perimeter":
            continue
        inter = _segment_rect_intersection_len(x1, y1, x2, y2, (ox, oy, ow, oh))
        if inter > 1e-4:
            wall_loss += refrac + atten * inter
    return float(MRM_PARAMS["tx_power"]) + fspl + wall_loss


def compute_direct_rssi_from_gw(px: float, py: float, obstacles: List[Tuple[float, float, float, float, str]]) -> float:
    gx, gy, _, _, _ = SITE_NODES[1]
    return compute_pair_rssi(gx, gy, px, py, obstacles)


def verify_site_geometry_and_connectivity() -> None:
    """Checks zero node-obstacle collisions, zero obstacle overlaps, and 100% 80-node MRM reachability."""
    all_obst = SITE_PERIMETER + BUILDING_WALLS_AND_OBSTACLES
    for nid, (nx, ny, role, _, _) in SITE_NODES.items():
        for ox, oy, ow, oh, kind in all_obst:
            if ox - 0.15 <= nx <= ox + ow + 0.15 and oy - 0.15 <= ny <= oy + oh + 0.15:
                raise ValueError(f"Node N{nid} ({role}) at ({nx}, {ny}) collides with {kind} ({ox},{oy},{ow},{oh})!")

    # Check obstacle-to-obstacle overlap
    for i in range(len(all_obst)):
        x1, y1, w1, h1, k1 = all_obst[i]
        for j in range(i + 1, len(all_obst)):
            x2, y2, w2, h2, k2 = all_obst[j]
            if (x1 < x2 + w2 and x1 + w1 > x2) and (y1 < y2 + h2 and y1 + h1 > y2):
                raise ValueError(f"Obstacle overlap: #{i} {k1} ({x1},{y1},{w1},{h1}) vs #{j} {k2} ({x2},{y2},{w2},{h2})")

    # Dijkstra reachability with margin above rx_sensitivity (-92.5 dBm)
    rx_sens = float(MRM_PARAMS["rx_sensitivity"])
    visited = {1}
    hops = {1: 0}
    parents = {1: 0}
    link_rssi = {1: 0.0}
    frontier = [1]
    while frontier:
        nxt = []
        for u in frontier:
            ux, uy, _, _, _ = SITE_NODES[u]
            for v, (vx, vy, _, _, _) in SITE_NODES.items():
                if v in visited:
                    continue
                rssi = compute_pair_rssi(ux, uy, vx, vy, all_obst)
                if rssi >= rx_sens + 2.5:  # require >= 2.5 dB fade margin!
                    visited.add(v)
                    hops[v] = hops[u] + 1
                    parents[v] = u
                    link_rssi[v] = round(rssi, 1)
                    nxt.append(v)
        frontier = nxt

    unreachable = sorted(set(SITE_NODES.keys()) - visited)
    if unreachable:
        raise RuntimeError(f"Unreachable nodes under +30% MRM loss: {unreachable}")
    print(f"  ✔ Geometry & RF check passed: 80/80 nodes reachable (max BFS hops = {max(hops.values())}, min link margin >= 2.5 dB).")


def build_mrm_csc(
    filepath: str,
    title: str,
    obstacles: List[Tuple[float, float, float, float, str]],
    include_areaviewer: bool = False,
    floorplan_path: str = "/home/periklis/wsn-fog-slm-jev/wsn/Gemini_Generated_Image_6ed83162afbbe148.jpeg",
    seed: int = 101,
) -> None:
    """Writes Cooja .csc file for the 80-node 350x160m Expanded Factory + Outdoor EV/IoT Site."""
    param_xml = "\n".join(f'      <{k} value="{v}" />' for k, v in MRM_PARAMS.items())
    obst_xml = ""
    if obstacles:
        items = "\n".join(f"        <obst>{x:.2f};{y:.2f};{w:.2f};{h:.2f}</obst>" for x, y, w, h, _ in obstacles)
        obst_xml = f"\n      <obstacles>\n{items}\n      </obstacles>"

    motes_xml = []
    for nid in sorted(SITE_NODES.keys()):
        x, y, role, zone, dom = SITE_NODES[nid]
        motes_xml.append(
            f"""      <!-- Node {nid}: {xml_escape(role)} ({xml_escape(zone)} | {dom}) -->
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
      <zoom_x>3.1</zoom_x>
      <zoom_y>3.1</zoom_y>
      <pan_x>28.0</pan_x>
      <pan_y>30.0</pan_y>
      <show_background>true</show_background>
      <show_obstacles>true</show_obstacles>
      <show_channel>true</show_channel>
      <show_radios>true</show_radios>
      <show_arrow>true</show_arrow>
      <background_image>{floorplan_path}</background_image>
      <back_start_x>{BACK_START_X}</back_start_x>
      <back_start_y>{BACK_START_Y}</back_start_y>
      <back_width>{BACK_WIDTH}</back_width>
      <back_height>{BACK_HEIGHT}</back_height>
      <resolution>95</resolution>
    </plugin_config>
    <bounds x="1" y="385" height="460" width="1360" z="1" />
  </plugin>
"""

    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<simconf version="2022112801">
  <simulation>
    <title>{xml_escape(title)}</title>
    <randomseed>{seed}</randomseed>
    <motedelay_us>1000000</motedelay_us>
    <radiomedium>
      org.contikios.mrm.MRM
{param_xml}{obst_xml}
    </radiomedium>
    <events>
      <logoutput>180000</logoutput>
    </events>
    <motetype>
      org.contikios.cooja.contikimote.ContikiMoteType
      <description>Expanded Site 350x160m 80-Node Industrial &amp; EV/IoT CoAP Node</description>
      <source>[CONFIG_DIR]/sensor-node-site.c</source>
      <commands>$(MAKE) -j$(CPUS) sensor-node-site.cooja TARGET=cooja</commands>
      <firmware>[CONFIG_DIR]/build/cooja/sensor-node-site.cooja</firmware>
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
      <viewport>2.35 0.0 0.0 2.35 24.0 16.0</viewport>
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
      <scriptfile>[CONFIG_DIR]/simulation_factory_site.js</scriptfile>
      <active>true</active>
    </plugin_config>
    <bounds x="1" y="850" height="200" width="1360" z="0" />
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
        f"cd /home/user/workspace/wsn && java -Xshare:off -Xmx3G -jar /home/user/contiki-ng/tools/cooja/build/libs/cooja.jar --no-gui /home/user/workspace/wsn/{csc_filename}",
    ]
    print(f"▶ Running Cooja MRM simulation (80 nodes, 350x160m): {csc_filename} ...")
    res = subprocess.run(cmd, cwd=WORKSPACE, capture_output=True, text=True)
    if res.returncode != 0:
        print("STDOUT:", res.stdout[-2500:])
        print("STDERR:", res.stderr[-2500:])
        raise RuntimeError(f"Cooja simulation {csc_filename} failed with code {res.returncode}")

    src_log = testlog_in_wsn if os.path.exists(testlog_in_wsn) else testlog_in_cooja
    shutil.copyfile(src_log, out_log)
    print(f"  ✔ Saved log to {out_log} ({os.path.getsize(out_log)} bytes)")


def parse_site_log(log_path: str) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    tx_times: Dict[Tuple[int, int], float] = {}
    rx_times: Dict[Tuple[int, int], float] = {}
    tx_per_node = Counter()
    rx_per_node = Counter()
    hops_per_node: Dict[int, List[int]] = defaultdict(list)
    parent_votes: Dict[int, Counter] = defaultdict(Counter)
    parent_rssi_samples: Dict[int, List[int]] = defaultdict(list)
    parent_etx_samples: Dict[int, List[float]] = defaultdict(list)
    energy_last: Dict[int, Tuple[int, int]] = {}
    fog_packets: List[Dict[str, Any]] = []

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
                if prssi_i > -105:
                    parent_rssi_samples[nid_i].append(prssi_i)
                parent_etx_samples[nid_i].append(int(petx) / 128.0)
            elif msg.startswith("MTR|ENERGY|"):
                _, _, nid, cpu, lpm, tx, rx, total = msg.split("|")
                if int(total) > 0:
                    energy_last[int(nid)] = (int(tx), int(total))
            elif msg.startswith("[FOG_INPUT]"):
                json_str = msg[len("[FOG_INPUT]"):].strip()
                try:
                    fog_packets.append(json.loads(json_str))
                except Exception:
                    pass

    latencies = [rx_times[k] - tx_times[k] for k in rx_times if k in tx_times and rx_times[k] >= tx_times[k]]
    indoor_lats = [rx_times[k] - tx_times[k] for k in rx_times if k in tx_times and k[0] <= 42 and rx_times[k] >= tx_times[k]]
    outdoor_lats = [rx_times[k] - tx_times[k] for k in rx_times if k in tx_times and k[0] >= 43 and rx_times[k] >= tx_times[k]]

    node_summary = {}
    gx, gy, _, _, _ = SITE_NODES[1]
    num_nodes = max(SITE_NODES.keys())
    for nid in range(2, num_nodes + 1):
        nx, ny, role, zone, dom = SITE_NODES[nid]
        dist_m = math.hypot(nx - gx, ny - gy)
        tx_c = tx_per_node[nid]
        rx_c = rx_per_node[nid]
        pdr = (rx_c / tx_c) if tx_c > 0 else 0.0
        dom_parent = parent_votes[nid].most_common(1)[0][0] if parent_votes[nid] else 0
        med_prssi = float(np.median(parent_rssi_samples[nid])) if parent_rssi_samples[nid] else -92.0
        med_etx = float(np.median(parent_etx_samples[nid])) if parent_etx_samples[nid] else 1.15
        med_hops = float(np.median(hops_per_node[nid])) if hops_per_node[nid] else 1.0
        tx_duty = (100.0 * energy_last[nid][0] / energy_last[nid][1]) if nid in energy_last else 0.0
        node_summary[nid] = {
            "role": role,
            "zone": zone,
            "domain": dom,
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

    stats = {
        "total_tx": total_tx,
        "total_rx": total_rx,
        "overall_pdr": round(total_rx / total_tx, 4) if total_tx > 0 else 0.0,
        "latency_p50_ms": round(float(np.median(latencies)), 2) if latencies else 0.0,
        "latency_p95_ms": round(float(np.percentile(latencies, 95)), 2) if latencies else 0.0,
        "indoor_latency_p50_ms": round(float(np.median(indoor_lats)), 2) if indoor_lats else 0.0,
        "outdoor_latency_p50_ms": round(float(np.median(outdoor_lats)), 2) if outdoor_lats else 0.0,
        "root_tx_duty_pct": round(root_tx_duty, 3),
        "nodes": node_summary,
    }
    return stats, fog_packets


def evaluate_fog_cache_expansion(packets: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Benchmarks the Indoor Fog JEV Engine on the 80-node stream for Cache K=8 vs Expanded Cache K=16."""
    from fog_node.jev_decision_engine import JEVDecisionEngine
    from fog_node.semantic_evaluator import SemanticEvaluator

    baseline_bytes = sum(
        len(
            json.dumps(
                {
                    "node": p["node"],
                    "seq": p["seq"],
                    "temp": p["temp"],
                    "vib": p["vib"],
                    "bat": p.get("bat", 100),
                    "event": "RAW_TELEMETRY",
                    "voi_score": 0.0,
                    "timestamp": 1734350000.0,
                }
            ).encode("utf-8")
        )
        for p in packets
    )

    out = {"n_packets": len(packets), "send_all_bytes": baseline_bytes}
    for k_cap in (8, 16, 24):
        ev = SemanticEvaluator(mode="heuristic")
        eng = JEVDecisionEngine(evaluator_mode="heuristic", evaluator=ev, cache_limit=k_cap)
        for p in packets:
            eng.process_telemetry({
                "node": p["node"],
                "seq": p["seq"],
                "temp": p["temp"],
                "vib": p["vib"],
                "bat": p.get("bat", 100),
            })
        b_sent = eng.stats["total_backhaul_bytes"]
        sav = ((baseline_bytes - b_sent) / baseline_bytes * 100.0) if baseline_bytes > 0 else 0.0
        out[f"cache_k{k_cap}"] = {
            "cache_limit": k_cap,
            "backhaul_bytes": b_sent,
            "savings_pct": round(sav, 2),
            "actions_caching": eng.stats["actions_caching"],
            "actions_summarization": eng.stats["actions_summarization"],
            "actions_direct_forward": eng.stats["actions_direct_forward"],
        }
    return out


def compute_mesh_coverage_rssi(
    px: float,
    py: float,
    relay_ids: List[int],
    obstacles: List[Tuple[float, float, float, float, str]],
) -> float:
    """Computes effective 2.4 GHz RSSI at (px, py) from Indoor Fog Root N1 & active RPL Relays."""
    best = compute_direct_rssi_from_gw(px, py, obstacles)
    for rid in relay_ids:
        rx, ry, _, _, _ = SITE_NODES[rid]
        r = compute_pair_rssi(rx, ry, px, py, obstacles)
        if r > best:
            best = r
    return best


def generate_comparison_figure(
    open_stats: Dict[str, Any],
    wall_stats: Dict[str, Any],
    cache_bench: Dict[str, Any],
    out_png: str,
) -> None:
    """
    Renders a comprehensive 4-panel figure on the 350x160m architectural floorplan:
      Panel A: 350x160m Floorplan + Direct RSSI from Indoor Fog N1 (+30% Wall Loss vs Open-Field Leakage) + 80-Node RPL Tree
      Panel B: 350x160m Floorplan + Multi-Hop Mesh RSSI Field (Wide Open-Field Car Park/EV/Yard vs Compartmentalized Indoor Rooms)
      Panel C: Signal Strength (RSSI dBm) vs Distance — Outdoor Open Field (EV Chargers/IoT) vs Indoor Walled Factory (+30% Obstacle Loss)
      Panel D: Expanded Fog Cache (K=16 vs K=8 vs Send-All) Backhaul Savings & Indoor/Outdoor RPL Hop Distribution
    """
    fig = plt.figure(figsize=(19.0, 15.5), dpi=280)
    gs = fig.add_gridspec(3, 2, height_ratios=[1.18, 1.18, 1.0], hspace=0.33, wspace=0.18)

    ax_dir = fig.add_subplot(gs[0, :])
    ax_mesh = fig.add_subplot(gs[1, :])
    ax_rssi = fig.add_subplot(gs[2, 0])
    ax_fog = fig.add_subplot(gs[2, 1])

    crop_img_path = os.path.join(STUDIO_ASSETS_DIR, "factory_site_350x160_crop.jpg")
    bg_img = Image.open(crop_img_path) if os.path.exists(crop_img_path) else None

    obst_walls = SITE_PERIMETER + BUILDING_WALLS_AND_OBSTACLES
    # Identify active relays (parents of >= 1 child in wall_stats)
    active_relays = sorted({
        int(v["preferred_parent"])
        for v in wall_stats["nodes"].values()
        if int(v["preferred_parent"]) > 1
    })

    xs = np.linspace(1.0, SITE_W - 1.0, 220)
    ys = np.linspace(1.0, SITE_H - 1.0, 100)

    grid_direct = np.zeros((len(ys), len(xs)))
    grid_mesh = np.zeros((len(ys), len(xs)))
    for iy, yv in enumerate(ys):
        for ix, xv in enumerate(xs):
            grid_direct[iy, ix] = max(-118.0, min(-54.0, compute_direct_rssi_from_gw(xv, yv, obst_walls)))
            grid_mesh[iy, ix] = max(-106.0, min(-54.0, compute_mesh_coverage_rssi(xv, yv, active_relays, obst_walls)))

    for idx, (ax, grid, vmin, vmax, cbar_lbl, ptitle) in enumerate([
        (
            ax_dir,
            grid_direct,
            -115,
            -58,
            "Άμεσο RSSI από Indoor Fog N1 (dBm)",
            f"A. Άμεσο Πεδίο Σήματος από τον Εσωτερικό Κόμβο Fog N1 (Control Room) & Δένδρο RPL 80 Κόμβων (+30% Απώλεια Εμποδίων: -18.2 dB/m)\n"
            f"PDR = {wall_stats['overall_pdr']*100:.1f}% | Καθυστέρηση Εσωτερικών Κόμβων p50 = {wall_stats['indoor_latency_p50_ms']:.1f} ms | "
            f"Εξωτερικών EV/IoT p50 = {wall_stats['outdoor_latency_p50_ms']:.1f} ms",
        ),
        (
            ax_mesh,
            grid_mesh,
            -102,
            -56,
            "Ενεργό RSSI Δικτύου RPL (dBm)",
            "B. Σύγκριση Κάλυψης Ανοιχτού Πεδίου (Εξωτερικό Parking / EV Chargers / Yard) vs Εσωτερικών Δωματίων με Τοίχους & Μηχανές\n"
            "Εξωτερικά (Open Field): Ομαλή διάδοση μεγάλης εμβέλειας (~110–175m) • Εσωτερικά (Walls/Steel): Έντονη σκίαση & εγκλωβισμός ανά δωμάτιο",
        ),
    ]):
        if bg_img is not None:
            ax.imshow(bg_img, extent=[0, SITE_W, SITE_H, 0], origin="upper", alpha=0.58, zorder=1)

        im = ax.imshow(
            grid,
            extent=[0, SITE_W, SITE_H, 0],
            origin="upper",
            cmap="RdYlGn",
            vmin=vmin,
            vmax=vmax,
            alpha=0.56,
            aspect="equal",
            zorder=2,
        )
        cbar = fig.colorbar(im, ax=ax, fraction=0.013, pad=0.01)
        cbar.set_label(cbar_lbl, fontsize=8.5)

        for ox, oy, ow, oh, kind in obst_walls:
            if kind == "Outer Perimeter":
                continue
            fc = "#7f1d1d" if "Firewall" in kind else ("#0c4a6e" if "Cold" in kind else ("#374151" if "Steel" in kind else "#111827"))
            hatch = "///" if "Steel" in kind else None
            ax.add_patch(patches.Rectangle((ox, oy), ow, oh, linewidth=0.7, edgecolor="black", facecolor=fc, hatch=hatch, zorder=4))

        # Draw RPL parent routing arrows on Panel A (and outdoor/bridge highlights on Panel B)
        for nid_raw, ninfo in wall_stats["nodes"].items():
            nid = int(nid_raw)
            pid = int(ninfo["preferred_parent"])
            if pid in SITE_NODES:
                x1, y1, _, _, dom = SITE_NODES[nid]
                x2, y2, _, _, _ = SITE_NODES[pid]
                arr_col = "#0284c7" if dom != "indoor" else "#1d4ed8"
                ax.annotate(
                    "",
                    xy=(x2, y2),
                    xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color=arr_col, lw=0.95, alpha=0.78, shrinkA=3.5, shrinkB=3.5),
                    zorder=6,
                )

        # Plot all 80 nodes distinguished by Indoor Industrial, Outdoor EV Chargers, and Outdoor IoT
        for nid, (nx, ny, role, _, dom) in SITE_NODES.items():
            if nid == 1:
                ax.scatter([nx], [ny], s=210, marker="*", facecolor="#dc2626", edgecolor="white", linewidth=1.3, zorder=9,
                           label="N1: Indoor Fog Gateway (Control Room)" if idx == 0 else None)
            elif dom == "outdoor_ev":
                ax.scatter([nx], [ny], s=68, marker="s", facecolor="#10b981", edgecolor="#064e3b", linewidth=0.9, zorder=8,
                           label="EV Chargers (Car Park Open Field)" if (idx == 0 and nid == 44) else None)
            elif dom == "outdoor_iot":
                ax.scatter([nx], [ny], s=58, marker="^", facecolor="#0ea5e9", edgecolor="#0c4a6e", linewidth=0.8, zorder=8,
                           label="Outdoor Open-Field IoT (Parking/Gate/Yard)" if (idx == 0 and nid == 43) else None)
            else:
                ax.scatter([nx], [ny], s=52, marker="o", facecolor="#f59e0b", edgecolor="#78350f", linewidth=0.8, zorder=8,
                           label="Indoor Walled Factory Motes" if (idx == 0 and nid == 4) else None)

            if nid in (1, 4, 9, 15, 28, 32, 33, 40, 42, 43, 44, 51, 61, 64, 66, 71, 74, 75, 78, 80):
                ax.text(nx, ny - 2.6, f"N{nid}", fontsize=6.4, fontweight="bold", ha="center", va="bottom",
                        color="#0f172a", bbox=dict(boxstyle="round,pad=0.08", facecolor="white", alpha=0.84, edgecolor="none"), zorder=10)

        if idx == 0:
            ax.legend(loc="upper right", fontsize=7.6, framealpha=0.92, ncol=2)

        ax.set_title(ptitle, fontsize=9.8, fontweight="bold")
        ax.set_xlabel("Μήκος Εγκατάστασης X (0 – 350 m)", fontsize=8.5)
        ax.set_ylabel("Πλάτος Y (0 – 160 m)", fontsize=8.5)
        ax.set_xlim(0, SITE_W)
        ax.set_ylim(SITE_H, 0)

    # Panel C: Indoor (Walled +30% Loss) vs Outdoor (Open Field) RSSI Change vs Distance
    d_curve = np.linspace(5.0, 290.0, 200)
    fspl_curve = float(MRM_PARAMS["tx_power"]) - 40.044 + float(MRM_PARAMS["system_gain_mean"]) - 20.0 * np.log10(d_curve)
    ax_rssi.plot(d_curve, fspl_curve, color="#16a34a", linestyle="-", linewidth=1.8, label="Θεωρητικό Ανοιχτό Πεδίο (Open-Field FSPL, 0 Τοίχοι)")

    indoor_ids = [n for n in range(2, 81) if SITE_NODES[n][4] == "indoor"]
    outdoor_ids = [n for n in range(2, 81) if SITE_NODES[n][4] != "indoor"]

    in_dists = [wall_stats["nodes"][n]["dist_to_gw_m"] for n in indoor_ids]
    in_direct = [max(-205.0, compute_direct_rssi_from_gw(SITE_NODES[n][0], SITE_NODES[n][1], obst_walls)) for n in indoor_ids]
    in_rpl = [wall_stats["nodes"][n]["parent_rssi_dbm"] for n in indoor_ids]

    out_dists = [wall_stats["nodes"][n]["dist_to_gw_m"] for n in outdoor_ids]
    # Direct from outdoor relay N43/N61/N66 or N1 to show pure open-field outdoor link vs indoor walled link
    out_direct_n1 = [max(-205.0, compute_direct_rssi_from_gw(SITE_NODES[n][0], SITE_NODES[n][1], obst_walls)) for n in outdoor_ids]
    out_rpl = [wall_stats["nodes"][n]["parent_rssi_dbm"] for n in outdoor_ids]

    ax_rssi.scatter(in_dists, in_direct, color="#dc2626", marker="x", s=42, linewidths=1.5,
                    label="Άμεσο RSSI από N1 — Εσωτερικοί Κόμβοι (Τοίχοι +30% Απώλεια)")
    ax_rssi.scatter(out_dists, out_direct_n1, color="#f97316", marker="+", s=45, linewidths=1.4,
                    label="Άμεσο RSSI από N1 — Εξωτερικοί Κόμβοι (Μόνο Εξωτ. Τοίχος Κτιρίου)")
    ax_rssi.scatter(in_dists, in_rpl, color="#7c3aed", marker="o", s=34, alpha=0.85,
                    label="Ενεργή Ζεύξη RPL — Εσωτερικά Δωμάτια (Multi-Hop μέσω Θυρών)")
    ax_rssi.scatter(out_dists, out_rpl, color="#0284c7", marker="^", s=42, alpha=0.92,
                    label="Ενεργή Ζεύξη RPL — Εξωτερικό Open Field (EV Chargers & IoT)")

    ax_rssi.axhline(-92.5, color="#475569", linestyle="--", linewidth=1.1, label="Κατώφλι Δέκτη (-92.5 dBm)")
    ax_rssi.set_title("C. Μεταβολή Ισχύος Σήματος (RSSI): Ανοιχτό Πεδίο (Έξω) vs Εσωτερικοί Τοίχοι (+30% Απώλεια)", fontsize=9.8, fontweight="bold")
    ax_rssi.set_xlabel("Απόσταση από Εσωτερικό Κόμβο Fog N1 (m)")
    ax_rssi.set_ylabel("Ισχύς Σήματος RSSI (dBm)")
    ax_rssi.set_ylim(-212, -48)
    ax_rssi.grid(True, linestyle=":", alpha=0.5)
    ax_rssi.legend(loc="lower left", fontsize=7.0, framealpha=0.93)

    # Panel D: Expanded Fog Cache Capacity (K=8 vs K=16 vs K=24 vs Send-All) on 80-Node Stream
    labels_k = ["Send-All\n(Cloud Baseline)", "Fog Cache K=8\n(Προηγούμενο)", "Fog Cache K=16\n(Νέο Αυξημένο ★)", "Fog Cache K=24\n(Μεγάλο Batch)"]
    k8 = cache_bench["cache_k8"]
    k16 = cache_bench["cache_k16"]
    k24 = cache_bench["cache_k24"]
    kb_vals = [
        cache_bench["send_all_bytes"] / 1024.0,
        k8["backhaul_bytes"] / 1024.0,
        k16["backhaul_bytes"] / 1024.0,
        k24["backhaul_bytes"] / 1024.0,
    ]
    sav_vals = [0.0, k8["savings_pct"], k16["savings_pct"], k24["savings_pct"]]
    colors_k = ["#64748b", "#3b82f6", "#10b981", "#0d9488"]

    bars = ax_fog.bar(labels_k, kb_vals, color=colors_k, edgecolor="#0f172a", width=0.52)
    for b, kb, sv in zip(bars, kb_vals, sav_vals):
        tag = f"{kb:.1f} KB" if sv == 0 else f"{kb:.1f} KB\n(-{sv:.1f}%)"
        ax_fog.text(b.get_x() + b.get_width() / 2, kb + max(kb_vals) * 0.025, tag,
                    ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#0f172a")

    ax_fog.set_title(
        f"D. Επίδραση Αύξησης Fog Cache (K=8 ➔ K=16) στη Ροή 80 Κόμβων ({cache_bench['n_packets']} Πακέτα CoAP)",
        fontsize=9.8,
        fontweight="bold",
    )
    ax_fog.set_ylabel("Συνολικός Όγκος Backhaul προς Cloud (KB)")
    ax_fog.set_ylim(0, max(kb_vals) * 1.24)
    ax_fog.grid(True, axis="y", linestyle=":", alpha=0.5)

    fig.suptitle(
        "Επεκταμένη Βιομηχανική Εγκατάσταση 56.000 m² (350×160 m, 80 Κόμβοι: Εργοστάσιο + EV Chargers + Outdoor IoT) — Cooja MRM (+30% Απώλεια Εμποδίων) & Fog Cache K=16",
        fontsize=12.0,
        fontweight="bold",
        y=0.988,
    )
    plt.savefig(out_png, bbox_inches="tight")
    plt.close(fig)
    print(f"  ✔ Saved 4-panel 350x160m site comparison figure to {out_png}")


def main() -> None:
    verify_site_geometry_and_connectivity()
    prepare_studio_cropped_floorplan()

    if "--dry-check" in sys.argv:
        return

    open_csc = os.path.join(WSN_DIR, "simulation_factory_site_open_350x160.csc")
    walls_csc = os.path.join(WSN_DIR, "simulation_factory_site_walls_350x160.csc")

    open_log = os.path.join(LOG_DIR, "factory_site_open_350x160.testlog")
    walls_log = os.path.join(LOG_DIR, "factory_site_walls_350x160.testlog")

    wsl_floorplan = "/home/periklis/wsn-fog-slm-jev/wsn/Gemini_Generated_Image_6ed83162afbbe148.jpeg"

    if "--csc-only" in sys.argv:
        build_mrm_csc(
            open_csc,
            "56000m2 Open-Field Site Baseline (350x160m - 80 Nodes - No Building Walls)",
            SITE_PERIMETER,
            include_areaviewer=True,
            floorplan_path=wsl_floorplan,
            seed=101,
        )
        build_mrm_csc(
            walls_csc,
            "56000m2 Expanded Factory + Car Park EV Chargers & Outdoor IoT (350x160m - 80 Nodes - +30% Obstacle Loss)",
            SITE_PERIMETER + BUILDING_WALLS_AND_OBSTACLES,
            include_areaviewer=True,
            floorplan_path=wsl_floorplan,
            seed=101,
        )
        print(f"  ✔ Generated GUI-ready Cooja MRM .csc files: {open_csc} & {walls_csc}")
        return

    if "--plot-only" not in sys.argv:
        build_mrm_csc(
            open_csc,
            "56000m2 Open-Field Site Baseline (350x160m - 80 Nodes - No Building Walls)",
            SITE_PERIMETER,
            include_areaviewer=False,
            floorplan_path=wsl_floorplan,
            seed=101,
        )
        build_mrm_csc(
            walls_csc,
            "56000m2 Expanded Factory + Car Park EV Chargers & Outdoor IoT (350x160m - 80 Nodes - +30% Obstacle Loss)",
            SITE_PERIMETER + BUILDING_WALLS_AND_OBSTACLES,
            include_areaviewer=False,
            floorplan_path=wsl_floorplan,
            seed=101,
        )

        if "--walls-only" not in sys.argv:
            run_cooja_headless("simulation_factory_site_open_350x160.csc", open_log)
        run_cooja_headless("simulation_factory_site_walls_350x160.csc", walls_log)

    # Enrich .csc files with MRM AreaViewer + background_image floorplan for live Cooja GUI!
    build_mrm_csc(
        open_csc,
        "56000m2 Open-Field Site Baseline (350x160m - 80 Nodes - No Building Walls)",
        SITE_PERIMETER,
        include_areaviewer=True,
        floorplan_path=wsl_floorplan,
        seed=101,
    )
    build_mrm_csc(
        walls_csc,
        "56000m2 Expanded Factory + Car Park EV Chargers & Outdoor IoT (350x160m - 80 Nodes - +30% Obstacle Loss)",
        SITE_PERIMETER + BUILDING_WALLS_AND_OBSTACLES,
        include_areaviewer=True,
        floorplan_path=wsl_floorplan,
        seed=101,
    )

    open_stats, _ = parse_site_log(open_log)
    wall_stats, wall_packets = parse_site_log(walls_log)
    cache_bench = evaluate_fog_cache_expansion(wall_packets)

    out_json = os.path.join(WORKSPACE, "experiments", "factory_350x160_results.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(
            {
                "mrm_obstacle_loss_factor": "+30% (-18.2 dB/m, -8.45 dB refraction)",
                "fog_cache_benchmark": cache_bench,
                "open_site_350x160": open_stats,
                "walled_site_350x160": wall_stats,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )

    out_png = os.path.join(WORKSPACE, "experiments", "factory_350x160_comparison.png")
    generate_comparison_figure(open_stats, wall_stats, cache_bench, out_png)

    print("\n================ 350x160m (80 NODES) EXPANDED SITE SUMMARY ================")
    print(f"Open-Field 350x160m : TX={open_stats['total_tx']}, RX={open_stats['total_rx']}, PDR={open_stats['overall_pdr']*100:.2f}%, "
          f"Lat p50={open_stats['latency_p50_ms']} ms (p95={open_stats['latency_p95_ms']} ms)")
    print(f"Walled+Outdoor Site : TX={wall_stats['total_tx']}, RX={wall_stats['total_rx']}, PDR={wall_stats['overall_pdr']*100:.2f}%, "
          f"Lat p50={wall_stats['latency_p50_ms']} ms (p95={wall_stats['latency_p95_ms']} ms)")
    print(f"Fog Cache K=8 -> K=16 Savings: {cache_bench['cache_k8']['savings_pct']}% -> {cache_bench['cache_k16']['savings_pct']}%")


if __name__ == "__main__":
    main()
