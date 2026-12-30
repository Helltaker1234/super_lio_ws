"""FAST-LIVO compatible interface for the Salon sensor bag."""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='true'),
        Node(
            package='super_lio', executable='super_lio_node', name='super_lio',
            output='screen',
            parameters=[os.path.join(get_package_share_directory('super_lio'),
                                     'config', 'salon_260811.yaml'),
                        {'use_sim_time': ParameterValue(LaunchConfiguration('use_sim_time'), value_type=bool)}],
            remappings=[('/lio/odom', '/aft_mapped_to_init'),
                        ('/lio/path', '/path'),
                        ('/lio/cloud_world', '/cloud_registered')],
        ),
    ])
