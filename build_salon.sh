#!/usr/bin/env bash
set -eo pipefail
cd /home/zenith/super_lio_ws
source /opt/ros/humble/setup.bash
source /home/zenith/ros2_ws/install/local_setup.bash
export MAKEFLAGS=-j1 CMAKE_BUILD_PARALLEL_LEVEL=1
exec colcon build --symlink-install --executor sequential "$@"
