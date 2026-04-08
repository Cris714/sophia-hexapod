from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument, ExecuteProcess
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch.conditions import IfCondition
from launch_ros.actions import Node
import os
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
    # Declare launch arguments
    sim_arg = DeclareLaunchArgument(
        'sim',
        default_value='true',
        description='Whether to launch the Genesis simulator'
    )
    rviz_arg = DeclareLaunchArgument(
        'rviz',
        default_value='true',
        description='Whether to launch the RViz visualization'
    )

    # Get launch configurations
    sim_enabled = LaunchConfiguration('sim')
    rviz_enabled = LaunchConfiguration('rviz')

    # 1. Incluimos el visualizador (que ya tiene RViz y el URDF)
    # Pasamos el argumento 'rviz' para que el launch hijo lo maneje
    description_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([
            os.path.join(get_package_share_directory('sophia_description'), 'launch', 'view_hexapod.launch.py')
        ]),
        launch_arguments={
            'mode': 'skeleton',
            'rviz': rviz_enabled
        }.items()
    )

    pkg_description = get_package_share_directory('sophia_description')
    params_file = os.path.join(pkg_description, 'config', 'robot_params.yaml')

    path_to_conda_python_sophia = "/home/kris/miniconda3/envs/sophia/bin/python3"
    path_to_conda_python_genesis = "/home/kris/miniconda3/envs/genesis/bin/python3"
    path_to_microros_setup = "/home/kris/microros_ws/install/setup.bash"

    # 2. El nodo Planner
    planner_node = Node(
        package='sophia_brain',
        executable='planner',
        name='hexapod_planner',
        parameters=[params_file],
    )

    # 3. El nodo Teleop
    teleop_node = Node(
        package='sophia_teleop',
        executable='teleop_web_controller',
        prefix=[path_to_conda_python_sophia],
        name='teleop_web_controller',
    )

    # 4. El nodo Genesis (Condicional al argumento 'sim')
    genesis_node = Node(
        package='sophia_sim',
        executable='genesis_node',
        prefix=[path_to_conda_python_genesis],
        name='genesis_node',
        condition=IfCondition(sim_enabled)
    )

    # 5. El agente micro-ROS (Para el ESP32 físico)
    # Usamos ExecuteProcess porque está en un workspace aparte no siempre 'ros-sourced'
    microros_agent = ExecuteProcess(
        cmd=[['bash -c "source ', path_to_microros_setup, ' && ros2 run micro_ros_agent micro_ros_agent udp4 --port 8888"']],
        shell=True,
        output='screen'
    )

    return LaunchDescription([
        sim_arg,
        rviz_arg,
        description_launch,
        planner_node,
        teleop_node,
        genesis_node,
        microros_agent
    ])