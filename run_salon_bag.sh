#!/usr/bin/env bash
set -eo pipefail
# Isolate replay from the robot's running control graph.
export ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-71}
source /opt/ros/humble/setup.bash
source /home/zenith/ros2_ws/install/local_setup.bash
source /home/zenith/salon_ros2_ws/install/local_setup.bash
source /home/zenith/super_lio_ws/install/local_setup.bash
exec ros2 launch super_lio salon_bag.launch.py "$@"
