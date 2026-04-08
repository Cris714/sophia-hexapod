from launch import LaunchDescription
from launch.actions import ExecuteProcess
from launch_ros.actions import Node

def generate_launch_description():

    path_to_conda_python_sophia = "/home/kris/miniconda3/envs/sophia/bin/python3"
    path_to_microros_setup = "/home/kris/microros_ws/install/setup.bash"

    calibration_node = Node(
        package='sophia_bringup',
        executable='calibration_node',
        prefix=[path_to_conda_python_sophia],
        name='servo_calibrator_ui',
        output='screen'
    )

    microros_agent = ExecuteProcess(
        cmd=[['bash -c "source ', path_to_microros_setup, ' && ros2 run micro_ros_agent micro_ros_agent udp4 --port 8888"']],
        shell=True,
        output='screen'
    )

    return LaunchDescription([
        calibration_node,
        microros_agent
    ])
