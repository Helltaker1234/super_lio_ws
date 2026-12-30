# Salon + Super-LIO (ROS 2 Humble / Jetson)

Upstream: https://github.com/Liansheng-Wang/Super-LIO, branch `ros2`, commit `f89f48dc7aea6cfa262f18e4d03b319e04e0dbd2`.
This workspace is separate from `/home/zenith/fast_ws`; the existing FAST-LIVO2 and Salon sources/configs are unchanged.

## Run the complete sensor-bag pipeline

```bash
ROS_DOMAIN_ID=71 /home/zenith/super_lio_ws/run_salon_bag.sh
```

Starts Super-LIO, the existing Salon DINO local mapping and HDIF/cost nodes,
then plays `/home/zenith/ros2bag/260811_132420_sensor` once at 1x with `/clock`.
The default startup delay is 30 wall seconds to allow model loading. All processing
nodes use `use_sim_time=true`. Ctrl+C stops this launch and its children.
Replay honors an existing `ROS_DOMAIN_ID` (this machine currently has 13).
The command above explicitly selects 71; an unset variable defaults to 71, to isolate it from the robot's
running control nodes. RViz and inspection terminals must use the same domain:

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=71
rviz2
# RViz Fixed Frame: camera_init
```

Options:

```bash
# Odometry + registered clouds only; no GPU models:
ROS_DOMAIN_ID=71 /home/zenith/super_lio_ws/run_salon_bag.sh mapping:=false cost:=false bag_delay:=3.0
# Start processors, then play/pause the bag yourself in another domain-71 terminal:
ROS_DOMAIN_ID=71 /home/zenith/super_lio_ws/run_salon_bag.sh play_bag:=false
# In the second terminal (after setting ROS_DOMAIN_ID=71):
source /home/zenith/ros2_ws/install/local_setup.bash
ros2 bag play /home/zenith/ros2bag/260811_132420_sensor --clock 100 --start-paused --disable-loan-message
```

`bag:=/absolute/path`, `rate:=0.5`, `mapping:=true/false`, `cost:=true/false`,
`bag_delay:=30.0` and `play_bag:=true/false` are launch arguments.
This launch does not start the MPPI planner or send drive commands to hardware.
Do not start another bag player, FAST-LIVO, or `zf` converter in the same domain;
they would duplicate clock, odom, TF or filtered-cloud publishers.

## Replace only the existing `fast` command

```bash
/home/zenith/super_lio_ws/run_super_lio.sh
```

This uses the terminal's existing ROS domain (normally 0). It starts only Super-LIO,
which also provides the filtered point cloud for Salon. Use the existing `map`,
`cost` and `zerobag` commands in matching-domain terminals, but do not run `fast`
or `zf` alongside it. Set Salon nodes to simulated time using the existing
`bagtime` function; Super-LIO already defaults to simulated time. For live sensors:

```bash
/home/zenith/super_lio_ws/run_super_lio.sh use_sim_time:=false
```

## Interface and calibration

| Topic | Type / frame |
|---|---|
| `/livox/lidar` input | `livox_interfaces/msg/CustomMsg`, exactly as recorded |
| `/livox/imu` input | `sensor_msgs/msg/Imu`; recorded acceleration is in g and Super-LIO initializes its scale |
| `/aft_mapped_to_init` | `nav_msgs/msg/Odometry`; parent `camera_init`, child `aft_mapped`; linear velocity in body coordinates |
| `/tf` | `camera_init → aft_mapped` |
| `/cloud_registered` | world cloud in `camera_init` |
| `/cloud_registered_local` | deskewed body cloud in `aft_mapped` |
| `/livox/lidar_filtered` | same deskewed body cloud, finite XYZ and `z <= 1.0 m`, for existing Salon config |
| `/path` | trajectory in `camera_init` |
| `/dino_gridmap`, `/shortrange_costmap` | existing Salon outputs |

Configuration: `src/super_lio/config/salon_260811.yaml`.
Copied from the active FAST-LIVO configuration (`rough_260623.yaml`):
LiDAR→IMU translation `[0.04165, 0.02326, -0.0284] m`, identity rotation,
`/livox/imu`, 0.8 m blind range, every third point, 0.1 m voxel downsampling,
and gravity alignment. Super-LIO's estimator/map parameters retain its own defaults.
FAST-LIVO's active configuration has `img_en: 0`, so both runs use LiDAR + IMU;
camera images remain inputs to Salon.

The stock converter labels its raw points `livox_frame`, while the installed
Salon mapper requires its cloud frame to exactly equal the odometry child frame.
This integration supplies points actually transformed/deskewed into the IMU frame,
with the same scan-end timestamp as the odometry. It does not merely rename the frame.
The filtered cloud follows Super-LIO's point reduction, so its density differs
from the raw converter. Different estimators will produce different trajectories;
this provides the same ROS interface, not numerically identical odometry.

## Build and validation

```bash
cd /home/zenith/super_lio_ws
source /opt/ros/humble/setup.bash
source /home/zenith/ros2_ws/install/local_setup.bash
MAKEFLAGS=-j1 CMAKE_BUILD_PARALLEL_LEVEL=1 colcon build --symlink-install --executor sequential
```

Local changes adapt the Livox message dependency, glog CMake discovery, explicit
TBB linking, frame names, body velocity, and Salon cloud publishing. LTO is disabled
to keep Jetson compilation memory reasonable. No Livox hardware driver is started.

`validation/summary.json`, `validation/launch.log` and `validation/trajectory.csv`
contain the replay check when generated. To repeat:

```bash
source /opt/ros/humble/setup.bash
python3 /home/zenith/super_lio_ws/scripts/verify_replay.py
```

The checker launches its own pipeline in domain 71, validates finite/monotonic odom,
unit quaternions, frames, cloud/odom timing and output counts, and stops only the
process group it started. There is no ground-truth trajectory in this bag, so this
checks operation and interface compatibility, not absolute localization accuracy.

## Verified replay (2026-11-03)

Full bag replay at 1x completed with the existing Salon models and configs:
3,107 odometry messages, 3,107 matching TF transforms, 3,107 filtered clouds,
1,886 DINO gridmaps and 2,475 costmaps. Odometry spans 310.893 sensor seconds
(the bag is 311.886 seconds; initialization consumes the beginning), about 10 Hz,
with a maximum observed inter-message stamp gap of 0.199 seconds. All frame,
finite-value, unit-quaternion, monotonic-time and cloud/odom timing checks passed.
All five processing nodes reported `use_sim_time=true`.
The full run inherited the terminal's domain 13; a separate short odometry replay
checks the explicit domain-71 command. Validation processes are stopped afterward.
