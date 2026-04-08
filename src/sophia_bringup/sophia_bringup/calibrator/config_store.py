from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, Any

from ament_index_python.packages import get_package_share_directory


def generate_default_config() -> Dict[str, Dict[str, Any]]:
    # Fallback in case package fails
    config: Dict[str, Dict[str, Any]] = {}
    legs = {"u": "superior", "c": "central", "b": "inferior"}
    sides = {"l": "izquierda", "r": "derecha"}
    joints = {"c": "Coxa", "f": "Femur", "t": "Tibia"}

    pin = 0
    for leg_key in ["u", "c", "b"]:
        for side_key in ["l", "r"]:
            for joint_key in ["c", "f", "t"]:
                label = f"{leg_key}{side_key}{joint_key}"
                name = f"{joints[joint_key]} {legs[leg_key]} {sides[side_key]}".capitalize()
                config[label] = {
                    "name": name,
                    "pin": pin,
                    "angle": 90,
                    "home_angle": 90,
                    "invert": False,
                    "min_angle": 0,
                    "max_angle": 180,
                    "min_pulse": 500,
                    "max_pulse": 2500,
                }
                pin += 1
    return config


class ConfigStore:
    def __init__(self, user_config_path: Path):
        self.user_config_path = user_config_path
        self._config = self._load()

    @property
    def data(self) -> Dict[str, Dict[str, Any]]:
        return self._config

    def _load(self) -> Dict[str, Dict[str, Any]]:
        # 1. Try to load from user config directory
        if self.user_config_path.exists():
            with self.user_config_path.open("r", encoding="utf-8") as file:
                return json.load(file)
        
        # 2. Try to load from sophia_description package generic config
        try:
            pkg_path = get_package_share_directory("sophia_description")
            pkg_config = Path(pkg_path) / "config" / "servos_config.json"
            if pkg_config.exists():
                with pkg_config.open("r", encoding="utf-8") as file:
                    return json.load(file)
        except Exception:
            pass

        # 3. Last fallback: generate empty config
        return generate_default_config()

    def save(self, new_config: Dict[str, Dict[str, Any]]) -> None:
        self._config = new_config
        self.user_config_path.parent.mkdir(parents=True, exist_ok=True)
        with self.user_config_path.open("w", encoding="utf-8") as file:
            json.dump(self._config, file, indent=4)
