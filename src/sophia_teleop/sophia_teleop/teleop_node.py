#!/usr/bin/env python3
import os
import json
import threading
import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import uvicorn

# --- ROS 2 Node ---
class TeleopPublisherNode(Node):
    def __init__(self):
        super().__init__('teleop_web_controller')
        self.cmd_pub = self.create_publisher(String, '/teleop_cmd', 10)

    def publish_cmd(self, cmd_dict):
        msg = String()
        msg.data = json.dumps(cmd_dict)
        self.cmd_pub.publish(msg)
        # Usamos el logger del nodo para que aparezca en la consola de ROS
        self.get_logger().info(f"Published: {msg.data}")

# --- FastAPI App ---
app = FastAPI()

# Esto se define fuera de main para que Uvicorn pueda encontrarlo
static_dir = os.path.join(os.path.dirname(__file__), 'static')
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/")
def read_root():
    return FileResponse(os.path.join(static_dir, 'index.html'))

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            cmd_dict = json.loads(data)
            # Accedemos al nodo global definido en main
            global_ros_node.publish_cmd(cmd_dict)
    except (WebSocketDisconnect, json.JSONDecodeError):
        pass

# --- LA FUNCIÓN MAIN ---
def main(args=None):
    rclpy.init(args=args)
    
    # Creamos el nodo como global para que el endpoint de FastAPI lo vea
    global global_ros_node
    global_ros_node = TeleopPublisherNode()

    # Lanzamos el spin de ROS en un hilo separado
    # Esto permite que el hilo principal se lo quede Uvicorn
    ros_thread = threading.Thread(target=lambda: rclpy.spin(global_ros_node), daemon=True)
    ros_thread.start()

    try:
        # Ejecutamos Uvicorn en el hilo principal
        global_ros_node.get_logger().info("Starting Web Server on http://0.0.0.0:8000")
        uvicorn.run(app, host="0.0.0.0", port=8000, log_level="error")
    except KeyboardInterrupt:
        pass
    finally:
        # Limpieza al cerrar
        global_ros_node.destroy_node()
        rclpy.shutdown()

if __name__ == "__main__":
    main()