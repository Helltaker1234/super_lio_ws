"""Replay the requested sensor bag with Super-LIO and existing Salon nodes."""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription, TimerAction
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import SetParameter


def include(package, filename, args=None, condition=None):
    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(get_package_share_directory(package), 'launch', filename)),
        launch_arguments=(args or {}).items(), condition=condition)


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('bag', default_value='/home/zenith/ros2bag/260811_132420_sensor'),
        DeclareLaunchArgument('rate', default_value='1.0'),
        DeclareLaunchArgument('mapping', default_value='true'),
        DeclareLaunchArgument('cost', default_value='true'),
        DeclareLaunchArgument('play_bag', default_value='true'),
        DeclareLaunchArgument('bag_delay', default_value='30.0', description='Wall seconds for DINO/model startup'),
        SetParameter(name='use_sim_time', value=True),
        include('super_lio', 'salon.launch.py'),
        include('physics_atv_visual_mapping', 'dino_localmapping.launch.py',
                condition=IfCondition(LaunchConfiguration('mapping'))),
        include('context_adaptation', 'online_hdif.launch.py',
                condition=IfCondition(LaunchConfiguration('cost'))),
        TimerAction(period=LaunchConfiguration('bag_delay'), actions=[
            ExecuteProcess(cmd=['ros2', 'bag', 'play', LaunchConfiguration('bag'),
                                '--clock', '100', '--rate', LaunchConfiguration('rate'),
                                '--disable-loan-message'], output='screen',
                           condition=IfCondition(LaunchConfiguration('play_bag'))),
        ]),
    ])
