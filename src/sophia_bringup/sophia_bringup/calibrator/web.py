from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, Any

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config_store import ConfigStore
from .ros_runtime import RosRuntime


class ServoData(BaseModel):
    pin: int
    angle: int
    home_angle: int
    invert: bool
    min_pulse: int
    max_pulse: int


BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "calibrator" / "static"
CONFIG_FILE = Path.home() / ".config" / "sophia_robot" / "servos_config.json"

config_store = ConfigStore(CONFIG_FILE)
ros_runtime = RosRuntime()


@asynccontextmanager
async def lifespan(app: FastAPI):
    ros_runtime.start()
    yield
    ros_runtime.stop()


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def get_dashboard() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/status")
def get_status() -> Dict[str, bool]:
    # Micro-ROS agent is managed by launch file now; we use connection state.
    connected = ros_runtime.node.is_connected if ros_runtime.node else False
    return {"agent_running": True, "mcu_connected": connected}


@app.get("/api/config")
def get_config() -> Dict[str, Dict[str, Any]]:
    return config_store.data


@app.post("/api/save")
def save_current_config(new_config: Dict[str, Dict[str, Any]]) -> Dict[str, str]:
    config_store.save(new_config)
    return {"status": "ok"}


is_syncing = False

@app.post("/api/sync")
def sync_config() -> Dict[str, Any]:
    global is_syncing
    if is_syncing:
        return {"status": "error", "message": "Ya se está sincronizando."}
    
    node = ros_runtime.node
    if not node or not node.is_connected:
        return {"status": "error", "message": "No hay conexión con el MCU."}

    is_syncing = True
    try:
        current_config = config_store.data
        # Explicit order matching planner_node.py ['rb_', 'rm_', 'rf_', 'lf_', 'lm_', 'lb_']
        # r = right, l = left
        # b = back (inferior), c = central, u = upper (front/superior)
        # joint: c = coxa, f = femur, t = tibia
        labels = [
            'brc', 'brf', 'brt', # rb_
            'crc', 'crf', 'crt', # rm_
            'urc', 'urf', 'urt', # rf_
            'ulc', 'ulf', 'ult', # lf_
            'clc', 'clf', 'clt', # lm_
            'blc', 'blf', 'blt'  # lb_
        ]
        
        flat_data = []
        for lbl in labels:
            servo = current_config.get(lbl, {})
            if not servo:
                # Should not happen with current ConfigStore, but for safety:
                flat_data.extend([0, 90, 500, 2500, 0, 0, 180])
                continue

            flat_data.extend([
                int(servo.get("pin", 0)),
                int(servo.get("home_angle", 90)),
                int(servo.get("min_pulse", 500)),
                int(servo.get("max_pulse", 2500)),
                1 if servo.get("invert", False) else 0,
                int(servo.get("min_angle", 0)),
                int(servo.get("max_angle", 180))
            ])
        
        # 18 servos * 7 params = 126 items
        success = node.publish_sync(flat_data)
        if success:
            return {"status": "ok", "message": "Sincronizado correctamente."}
        else:
            return {"status": "error", "message": "Tiempo de espera agotado sin respuesta del MCU."}
    finally:
        is_syncing = False


@app.post("/api/move/{label}")
def move_servo(label: str, data: ServoData) -> Dict[str, Any]:
    node = ros_runtime.node
    if not node:
        return {"error": "Node not ready"}

    node.publish_servo(data.pin, data.angle, data.min_pulse, data.max_pulse)

    if label in config_store.data:
        config_store.data[label].update(data.model_dump())

    return {"status": "published", "sent": data.model_dump()}
