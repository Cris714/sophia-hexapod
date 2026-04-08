#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from ament_index_python.packages import get_package_share_directory
import genesis as gs
import numpy as np
import os

class GenesisHexapodNode(Node):
    def __init__(self):
        super().__init__('genesis_hexapod_sim')
        
        # 1. Parámetros de ROS 2
        self.declare_parameter('show_viewer', True)
        self.declare_parameter('urdf_file', 'sophia_hexapod.urdf')
        
        show_viewer = self.get_parameter('show_viewer').value
        urdf_name = self.get_parameter('urdf_file').value
        
        # 2. Localizar URDF en el paquete sophia_description
        # Importante: Genesis lee .urdf planos, no .xacro directamente.
        try:
            pkg_description = get_package_share_directory('sophia_description')
            self.urdf_path = os.path.join(pkg_description, 'urdf', urdf_name)
            
            if not os.path.exists(self.urdf_path):
                self.get_logger().error(f"Archivo URDF no encontrado en: {self.urdf_path}")
                raise FileNotFoundError(f"No se encontró {urdf_name}")
                
        except Exception as e:
            self.get_logger().fatal(f"Error al localizar sophia_description: {e}")
            return
        
        # 3. Inicializar Genesis
        gs.init(seed=0, backend=gs.gpu)
        
        self.scene = gs.Scene(
            show_viewer=show_viewer,
            sim_options=gs.options.SimOptions(dt=0.01),
            rigid_options=gs.options.RigidOptions(enable_self_collision=False),
            viewer_options=gs.options.ViewerOptions(
                camera_pos=(1.0, 1.0, 1.0),
                camera_lookat=(0.0, 0.0, 0.0),
                camera_up=(0, 0, 1),
            )
        )
        
        self.plane = self.scene.add_entity(gs.morphs.Plane(), material=gs.materials.Rigid(friction=1.5))
        self.robot = self.scene.add_entity(
            gs.morphs.URDF(file=self.urdf_path, pos=(0, 0, 0.05), fixed=False),
            material=gs.materials.Rigid(friction=1.5)
        )
        
        self.scene.build()
        
        # 4. Configuración de Joints
        self.jnt_names = []
        for prefix in ['rf_', 'rm_', 'rb_', 'lf_', 'lm_', 'lb_']:
            self.jnt_names.extend([
                f"{prefix}coxa_joint",
                f"{prefix}coxa_link_to_{prefix}femur_link",
                f"{prefix}femur_link_to_{prefix}tibia_link"
            ])
            
        self.dofs_idx = [self.robot.get_joint(name).dof_idx_local for name in self.jnt_names]
        
        # Ganancias PD y límites (Valores de tu script)
        self.robot.set_dofs_armature([0.0000055] * 18, self.dofs_idx)
        self.robot.set_dofs_kp([0.8] * 18, self.dofs_idx)
        self.robot.set_dofs_kv([0.04] * 18, self.dofs_idx)
        self.robot.set_dofs_force_range([-0.2] * 18, [0.2] * 18, self.dofs_idx)
        
        self.target_positions = np.zeros(18)

        # 5. Suscripción a comandos
        self.sub = self.create_subscription(JointState, '/joint_commands', self.joint_cmd_callback, 10)
        
        self.get_logger().info(f"Genesis iniciado con URDF: {urdf_name}")

    def joint_cmd_callback(self, msg: JointState):
        for name, pos in zip(msg.name, msg.position):
            if name in self.jnt_names:
                idx = self.jnt_names.index(name)
                self.target_positions[idx] = pos

    def step_simulation(self):
        """Un solo paso de física y procesamiento de callbacks de ROS."""
        # Procesar mensajes de ROS pendientes (sin bloquear)
        rclpy.spin_once(self, timeout_sec=0)
        
        # Aplicar control y avanzar física
        self.robot.control_dofs_position(self.target_positions, self.dofs_idx)
        self.scene.step()

def main(args=None):
    rclpy.init(args=args)
    sim_node = GenesisHexapodNode()
    
    try:
        while rclpy.ok():
            sim_node.step_simulation()
    except KeyboardInterrupt:
        pass
    finally:
        sim_node.destroy_node()
        rclpy.shutdown()

if __name__ == "__main__":
    main()