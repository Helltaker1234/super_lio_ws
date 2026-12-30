#!/usr/bin/env bash
set -eo pipefail
source /opt/ros/humble/setup.bash
source /home/zenith/ros2_ws/install/local_setup.bash
source /home/zenith/fast_ws/install/local_setup.bash
source /home/zenith/super_lio_ws/install/local_setup.bash
export ROS_DOMAIN_ID=72
exec python3 /home/zenith/super_lio_ws/benchmark_20261110/run_benchmark.py
