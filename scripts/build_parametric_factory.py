"""
Parametric Cooja MRM Generator for the 200x50m (10,000 m^2, 28-node) Factory.
Reads wsn/parametric_factory_config.json (Mote/MRM parameters + custom_objects)
and generates wsn/simulation_factory_parametric_200x50.csc ready for Cooja GUI or Headless.
"""

import argparse
import json
import os
import sys

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT_DIR)

from experiments.run_factory_200x50_comparison import (
    FACTORY_NODES,
    INTERIOR_OBSTACLES,
    MRM_PARAMS,
    OUTER_WALLS,
    build_mrm_csc,
)


def generate_parametric_csc(config_path: str, out_csc: str, include_base_walls: bool = True) -> None:
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    # Apply parametric MRM overrides
    mrm_overrides = cfg.get("mrm_params", {})
    for k, v in mrm_overrides.items():
        if k in MRM_PARAMS:
            MRM_PARAMS[k] = str(v)

    obstacles = list(OUTER_WALLS)
    if include_base_walls:
        obstacles.extend(INTERIOR_OBSTACLES)

    custom_objs = cfg.get("custom_objects", [])
    for obj in custom_objs:
        obstacles.append((
            float(obj["x"]),
            float(obj["y"]),
            float(obj["w"]),
            float(obj["h"]),
            str(obj.get("kind", "Custom Obstacle")),
        ))

    title = cfg.get("title", "Parametric 200x50m Factory (Cooja MRM)")
    seed = int(cfg.get("seed", 101))
    build_mrm_csc(
        filepath=out_csc,
        title=title,
        obstacles=obstacles,
        include_areaviewer=True,
        seed=seed,
    )
    print(f"Generated parametric Cooja MRM simulation: {out_csc}")
    print(f"  Total obstacles: {len(obstacles)} (including {len(custom_objs)} custom objects)")
    print(f"  Nodes: {len(FACTORY_NODES)} | MRM rx_sensitivity={MRM_PARAMS['rx_sensitivity']} dBm | obstacle_attenuation={MRM_PARAMS['obstacle_attenuation']} dB/m")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build Parametric 200x50m Cooja MRM .csc")
    parser.add_argument(
        "--config",
        default=os.path.join(ROOT_DIR, "wsn", "parametric_factory_config.json"),
        help="Path to parametric JSON config",
    )
    parser.add_argument(
        "--out",
        default=os.path.join(ROOT_DIR, "wsn", "simulation_factory_parametric_200x50.csc"),
        help="Output .csc file path",
    )
    parser.add_argument(
        "--no-base-walls",
        action="store_true",
        help="Omit default factory interior walls and keep only outer walls + custom_objects",
    )
    args = parser.parse_args()
    generate_parametric_csc(args.config, args.out, include_base_walls=not args.no_base_walls)
