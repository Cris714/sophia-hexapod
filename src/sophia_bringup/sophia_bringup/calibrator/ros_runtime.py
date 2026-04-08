from __future__ import annotations

import os
import threading
from dataclasses import dataclass
from typing import Optional, List

import rclpy
from rclpy.node import Node
from std_msgs.msg import Int32MultiArray, Bool


class ServoCalibratorNode(Node):
    def __init__(self) -> None:
        super().__init__("servo_calibrator_ui")
        self.publisher_ = self.create_publisher(Int32MultiArray, "/servo_control", 10)
        self.sync_publisher_ = self.create_publisher(Int32MultiArray, "/calibration_sync", 10)
        self.sync_sub_ = self.create_subscription(Bool, "/calibration_sync_ack", self.sync_ack_callback, 10)
        
        self.is_connected = False
        self.timer = self.create_timer(1.0, self.check_subscribers)
        self.sync_event = threading.Event()

    def check_subscribers(self) -> None:
        self.is_connected = self.count_subscribers("/servo_control") > 0

    def publish_servo(self, pin: int, angle: int, min_pulse: int, max_pulse: int) -> None:
        msg = Int32MultiArray()
        msg.data = [int(pin), int(angle), int(min_pulse), int(max_pulse)]
        self.publisher_.publish(msg)

    def sync_ack_callback(self, msg: Bool) -> None:
        if msg.data:
            self.sync_event.set()

    def publish_sync(self, flat_data: List[int]) -> bool:
        self.sync_event.clear()
        msg = Int32MultiArray()
        msg.data = flat_data
        self.sync_publisher_.publish(msg)
        # Wait up to 5 seconds for acknowledgment
        success = self.sync_event.wait(timeout=5.0)
        return success


@dataclass
class RosRuntime:
    node: Optional[ServoCalibratorNode] = None

    def start(self) -> None:
        print("\n" + "=" * 50)
        print("STARTING ROS 2 CALIBRATION NODE")
        print("=" * 50)
        threading.Thread(target=self._spin_ros_node, daemon=True).start()

    def stop(self) -> None:
        print("\n" + "=" * 50)
        print("STOPPING ROS 2 CALIBRATION NODE")
        print("=" * 50)

    def _spin_ros_node(self) -> None:
        rclpy.init()
        self.node = ServoCalibratorNode()
        self.node.get_logger().set_level(rclpy.logging.LoggingSeverity.INFO)
        self.node.get_logger().info("UI node started and publishing on /servo_control")

        try:
            rclpy.spin(self.node)
        except Exception as exc:
            print(f"[ROS NODE ERROR] {exc}")
        finally:
            if self.node:
                self.node.destroy_node()
            rclpy.shutdown()

