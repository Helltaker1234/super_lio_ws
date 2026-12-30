#!/usr/bin/env bash
set -eo pipefail
source /opt/ros/humble/setup.bash
source /home/zenith/ros2_ws/install/local_setup.bash
source /home/zenith/super_lio_ws/install/local_setup.bash
exec ros2 launch super_lio salon.launch.py "$@"
