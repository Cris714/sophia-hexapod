import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration, Command
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

def launch_setup(context, *args, **kwargs):
    pkg_path = get_package_share_directory('sophia_description')
    
    # Resolve the launch configurations
    mode = LaunchConfiguration('mode').perform(context)
    rviz_enabled = LaunchConfiguration('rviz').perform(context).lower() == 'true'
    
    mapping = {
        'skeleton': 'skeleton.urdf.xacro',
        'real': 'sophia_hexapod.urdf.xacro'
    }
    
    # Use fallback if mode is not in mapping
    xacro_filename = mapping.get(mode, 'skeleton.urdf.xacro')
    xacro_file_path = os.path.join(pkg_path, 'urdf', xacro_filename)
    
    # 2. Ruta dinámica según el argumento
    xacro_file = Command(['xacro ', xacro_file_path])

    # Robot State Publisher (Always needed for description)
    robot_state_publisher_node = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[{'robot_description': ParameterValue(xacro_file, value_type=str)}]
    )
    
    nodes_to_launch = [robot_state_publisher_node]

    if rviz_enabled:
        # Tu Nodo Visualizador (El que maneja /joint_commands -> /joint_states)
        visualizer_node = Node(
            package='sophia_description',
            executable='visualizer',
            name='rviz_visualizer'
        )
        
        # RViz2
        rviz_node = Node(
            package='rviz2',
            executable='rviz2',
            arguments=['-d', os.path.join(pkg_path, 'rviz', 'config.rviz')]
        )
        nodes_to_launch.extend([visualizer_node, rviz_node])

    return nodes_to_launch

def generate_launch_description():
    # 1. Declarar argumentos
    mode_arg = DeclareLaunchArgument(
        'mode',
        default_value='skeleton',
        description='Escoger entre "skeleton" o "real"'
    )
    rviz_arg = DeclareLaunchArgument(
        'rviz',
        default_value='true',
        description='Whether to launch the RViz visualization'
    )

    return LaunchDescription([
        mode_arg,
        rviz_arg,
        OpaqueFunction(function=launch_setup)
    ])