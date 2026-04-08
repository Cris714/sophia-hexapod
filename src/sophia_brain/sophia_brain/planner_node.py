#!/usr/bin/env python3
"""
Hexapod ROS 2 Planner Node
Based 1:1 on the C++ firmware (node-planner/src).
Publishes 18-DOF joint angles to /joint_commands at 20Hz.
Fixed axes match precisely what leg.h does for inverse kinematics.
"""
import json
import rclpy
import threading

import numpy as np
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import String, Float32MultiArray
from rclpy.executors import MultiThreadedExecutor
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
from rclpy.qos import QoSProfile, ReliabilityPolicy

from .kinematics_utils import T, InverseKinematics

class BodyFrameControl:
    _T_BMs = [
        T( 3.025, 0,  5.25, 0,  np.deg2rad(-60),  0),
        T(  6.05, 0,     0, 0,  0,                 0),
        T( 3.025, 0, -5.25, 0,  np.deg2rad(-300),  0),
        T(-3.025, 0, -5.25, 0,  np.deg2rad(-240),  0),
        T( -6.05, 0,     0, 0,  np.deg2rad(-180),  0),
        T(-3.025, 0,  5.25, 0,  np.deg2rad(-120),  0),
    ]

    def __init__(self):
        T_SB_i = T(0, 0, 0, 0, 0, 0)
        T_MC_rest = T(7, -7, 0, 0, 0, 0)

        self._T_MCs_f = [T_MC_rest.copy() for _ in range(6)]
        self._T_SCs = [T_SB_i @ self._T_BMs[i] @ T_MC_rest for i in range(6)]

    def send_multiple(self, movs, targets):
        moved = [False] * 6
        for move, target in zip(movs, targets):
            T_SB_f = T(*move)
            for j, active in enumerate(target):
                if active:
                    if moved[j]:
                        raise RuntimeError("Overlapping leg moves")
                    moved[j] = True
                    T_SM_j_inv = np.linalg.inv(T_SB_f @ self._T_BMs[j])
                    self._T_MCs_f[j] = T_SM_j_inv @ self._T_SCs[j]

        return [self._T_MCs_f[i][:3, 3].tolist() for i in range(6)]

class State:
    def __init__(self, lifting_height=-2.5, desp_max=6.0, phi_max=np.deg2rad(13)):
        self.lifting_height  = lifting_height
        self.d_max           = desp_max
        self.phi_max         = phi_max
        self.yaw             = 0.0
        self.angular_speed   = 0.0
        self.linear_speed    = 0.0
        self.last_nonzero_ls = 0.0
        self.last_nonzero_as = 0.0

        self._cycle_length    = 0
        self._cycle_state     = 0
        self._soft_stop_cycle = False
        self._stages          = 2

        self.gait_offsets = np.array([0.0, 1.0, 0.0, 1.0, 0.0, 1.0])
        self.coords       = np.zeros((6, 6), dtype=float)
        self.steady_state = np.zeros(6,      dtype=float)

    def set_yaw(self, yaw):
        if self.linear_speed > 1e-3:
            self.yaw = yaw

    def set_linear_speed(self, linear_speed):
        if linear_speed >= 1e-3:
            self.last_nonzero_ls = linear_speed
        self.linear_speed = linear_speed
        self._adjust_cycle()

    def set_angular_speed(self, angular_speed):
        if abs(angular_speed) > 1e-3:
            self.last_nonzero_as = angular_speed
        self.angular_speed = angular_speed
        self._adjust_cycle()

    def set_steady_state(self, x=None, y=None, z=None, theta=None, phi=None, psi=None):
        vals = [x, y, z, theta, phi, psi]
        for i, v in enumerate(vals):
            if v is not None:
                self.steady_state[i] = v

    def set_gait_mode(self, mode):
        modes = {
            "ripple":  (np.array([1.0, 0.0, 2.0, 1.0, 0.0, 2.0]), 3),
            "tri":     (np.array([0.0, 1.0, 0.0, 1.0, 0.0, 1.0]), 2),
            "cascade": (np.array([0.0, 1.0, 2.0, 3.0, 4.0, 5.0]), 6),
        }
        if mode not in modes:
            mode = "ripple"
        self.gait_offsets, self._stages = modes[mode]

    def _adjust_cycle(self):
        N_lin = 0 if abs(self.linear_speed) < 1e-3 else \
            round(self._stages * self.d_max / ((self._stages - 1) * abs(self.linear_speed)))
        N_ang = 0 if abs(self.angular_speed) < 1e-3 else \
            round(2 * self._stages * self.phi_max / ((self._stages - 1) * abs(self.angular_speed)))
        prev = self._cycle_length

        if N_lin == 0 and N_ang == 0:
            self._soft_stop_cycle = True
        elif N_ang == 0:
            self._cycle_length = N_lin
        elif N_lin == 0:
            self._cycle_length = N_ang
        else:
            self._cycle_length = min(N_lin, N_ang)

        if prev > 0:
            self._cycle_state = round(self._cycle_length * self._cycle_state / prev)

    def _get_target_coords(self, offset):
        if self._cycle_length == 0:
            return np.zeros(6, dtype=float)

        sp   = (self._cycle_state + offset) % self._cycle_length
        d_xz = (self._stages - 1) * self.linear_speed * self._cycle_length / self._stages
        sign = -1 if sp < self._cycle_length / self._stages else 1

        return np.array([
            sign * d_xz / 2 * np.sin(self.yaw),                                            # x
            self.lifting_height * np.sin((np.pi * self._stages * sp - np.pi/6) / self._cycle_length) if sp < self._cycle_length / self._stages else 0.0,    # y
            sign * d_xz / 2 * np.cos(self.yaw),                                            # z
            0.0,                                                                                      # theta
            sign * (self._stages - 1) * self.angular_speed * self._cycle_length / (2 * self._stages),                           # phi
            0.0                                                                                       # psi
        ], dtype=float)

    def next_state(self):
        for i in range(6):
            offset        = int(self.gait_offsets[i] / self._stages * self._cycle_length)
            target_coords = self._get_target_coords(offset)

            diff  = target_coords - self.coords[i]
            D_hat = diff / (np.abs(diff) + 1e-9)

            ub_x   = abs(self.coords[i, 0]) if (abs(target_coords[0]) < 1e-3 and
                        abs(target_coords[0] - self.coords[i, 0]) > abs(self.last_nonzero_ls * np.sin(self.yaw))) \
                     else abs(target_coords[0])
            ub_z   = abs(self.coords[i, 2]) if (abs(target_coords[2]) < 1e-3 and
                        abs(target_coords[2] - self.coords[i, 2]) > abs(self.last_nonzero_ls * np.cos(self.yaw))) \
                     else abs(target_coords[2])
            ub_phi = abs(self.coords[i, 4]) if (abs(target_coords[4]) < 1e-3 and
                        abs(target_coords[4] - self.coords[i, 4]) > abs(self.last_nonzero_as)) \
                     else abs(target_coords[4])

            sx   = abs(self.last_nonzero_ls * np.sin(self.yaw))
            sz   = abs(self.last_nonzero_ls * np.cos(self.yaw))
            sphi = abs(self.last_nonzero_as)

            if self._cycle_length > 0 and \
               (self._cycle_state + offset) % self._cycle_length < self._cycle_length / self._stages:
                sx   *= (self._stages - 1)
                sz   *= (self._stages - 1)
                sphi *= (self._stages - 1)

            self.coords[i, 0] = np.clip(self.coords[i, 0] + sx   * D_hat[0], -ub_x,   ub_x)
            self.coords[i, 1] = target_coords[1]
            self.coords[i, 2] = np.clip(self.coords[i, 2] + sz   * D_hat[2], -ub_z,   ub_z)
            self.coords[i, 4] = np.clip(self.coords[i, 4] + sphi * D_hat[4], -ub_phi, ub_phi)

        if self._cycle_length > 0:
            self._cycle_state = (self._cycle_state + 1) % self._cycle_length
            maxX = np.max(self.coords[:, 0])
            maxZ = np.max(self.coords[:, 2])
            if self._soft_stop_cycle and self._cycle_state == 0 and \
               np.sqrt(maxX**2 + maxZ**2) < 1e-3:
                self._cycle_state     = 0
                self._cycle_length    = 0
                self._soft_stop_cycle = False

        movs    = [(self.coords[i] + self.steady_state).tolist() for i in range(6)]
        targets = [list(np.eye(6, dtype=int)[i]) for i in range(6)]
        return movs, targets

LEG_PREFIXES = ['rb_', 'rm_', 'rf_', 'lf_', 'lm_', 'lb_']

class HexapodPlannerNode(Node):
    def __init__(self):
        super().__init__('hexapod_planner')

        self.declare_parameter('hip_length', 0.35)
        self.declare_parameter('femur_length', 0.45)
        self.declare_parameter('tibia_length', 0.90)

        self.HIP_LENGTH   = self.get_parameter('hip_length').value
        self.FEMUR_LENGTH = self.get_parameter('femur_length').value
        self.TIBIA_LENGTH = self.get_parameter('tibia_length').value

        self.get_logger().info(f"Sophia configurada con Hip: {self.HIP_LENGTH}, Femur: {self.FEMUR_LENGTH}, Tibia: {self.TIBIA_LENGTH}")

        self.ik = InverseKinematics(self.HIP_LENGTH, self.FEMUR_LENGTH, self.TIBIA_LENGTH)

        self.pub = self.create_publisher(JointState, '/joint_commands', 10)
        
        qos_best_effort = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            depth=10
        )
        self.hardware_pub = self.create_publisher(Float32MultiArray, '/hardware_joint_commands', qos_best_effort)

        self.bfc   = BodyFrameControl()
        self.state = State(phi_max=np.deg2rad(15))
        self.gait_lock = threading.Lock()
        
        self.state.set_linear_speed(0.0)
        self.state.set_yaw(0.0)

        self.timer_cb_group = MutuallyExclusiveCallbackGroup()
        self.timer = self.create_timer(0.05, self._tick, callback_group=self.timer_cb_group)
        
        self.sub_cb_group = MutuallyExclusiveCallbackGroup()
        self.teleop_sub = self.create_subscription(String, '/teleop_cmd', self.teleop_callback, 10, callback_group=self.sub_cb_group)

        self.get_logger().info("HexapodPlannerNode ready — publishing to /joint_commands at 20 Hz")

    def teleop_callback(self, msg):
        try:
            cmd = json.loads(msg.data)
            with self.gait_lock:
                if 'linear_speed' in cmd:
                    self.state.set_linear_speed(cmd['linear_speed'] * 1.2)
                if 'angular_speed' in cmd:
                    self.state.set_angular_speed(cmd['angular_speed'] * -np.deg2rad(5))
                if 'yaw' in cmd:
                    self.state.set_yaw(cmd['yaw'] * np.pi - np.pi/2)
                if 'steady_state' in cmd:
                    ss = cmd['steady_state']
                    self.state.set_steady_state(
                        x=ss.get('x', 0) * -2.0,
                        y=ss.get('y', 0) * 3.0,
                        z=ss.get('z', 0) * -2.0,
                        theta=ss.get('theta', 0) * np.deg2rad(15),
                        phi=ss.get('phi', 0) * -np.deg2rad(15),
                        psi=ss.get('psi', 0) * -np.deg2rad(15)
                    )
        except Exception as e:
            self.get_logger().error(f"Error parsing teleop command: {e}")

    def _tick(self):
        with self.gait_lock:
            movs, targets = self.state.next_state()
        foot_positions = self.bfc.send_multiple(movs, targets)

        msg = JointState()
        msg.header.stamp = self.get_clock().now().to_msg()
        hw_msg = Float32MultiArray()

        for i, (x, y, z) in enumerate(foot_positions):
            t0, t1, t2 = self.ik.leg_ik(x, y, z)
            prefix = LEG_PREFIXES[i]
            msg.name.extend([
                f"{prefix}coxa_joint",
                f"{prefix}coxa_link_to_{prefix}femur_link",
                f"{prefix}femur_link_to_{prefix}tibia_link",
            ])
            msg.position.extend([-t0, -t1, -t2])
            hw_msg.data.extend([float(-t0), float(-t1), float(-t2)])

        self.pub.publish(msg)
        self.hardware_pub.publish(hw_msg)

def main(args=None):
    rclpy.init(args=args)
    node = HexapodPlannerNode()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()