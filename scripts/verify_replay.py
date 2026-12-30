#!/usr/bin/env python3
"""Run an isolated replay and verify real odom, cloud, TF and Salon outputs."""
import argparse
import collections
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import time

import rclpy
from rclpy.qos import qos_profile_sensor_data
from nav_msgs.msg import Odometry
from sensor_msgs.msg import PointCloud2
from grid_map_msgs.msg import GridMap
from tf2_msgs.msg import TFMessage

parser = argparse.ArgumentParser()
parser.add_argument('--domain', default='71')
parser.add_argument('--seconds', type=float, default=370)
parser.add_argument('--output', default='/home/zenith/super_lio_ws/validation')
parser.add_argument('launch_args', nargs='*')
args = parser.parse_args()
os.environ['ROS_DOMAIN_ID'] = args.domain
out = Path(args.output)
out.mkdir(parents=True, exist_ok=True)
rclpy.init(args=[])
node = rclpy.create_node('super_lio_replay_verifier')
counts = collections.Counter()
errors = collections.Counter()
first_stamp = last_stamp = None
first_pos = last_pos = None
max_speed = max_radius = max_gap = 0.0
trajectory = []
last_odom = None


def odom(msg):
    global first_stamp, last_stamp, first_pos, last_pos, max_speed, max_radius, max_gap, last_odom
    counts['odom'] += 1
    p, q, v = msg.pose.pose.position, msg.pose.pose.orientation, msg.twist.twist.linear
    values = [p.x, p.y, p.z, q.x, q.y, q.z, q.w, v.x, v.y, v.z]
    if not all(map(math.isfinite, values)):
        errors['nonfinite_odom'] += 1
    if msg.header.frame_id != 'camera_init' or msg.child_frame_id != 'aft_mapped':
        errors['odom_frame'] += 1
    if abs(sum(x*x for x in [q.x,q.y,q.z,q.w])-1) > 1e-3:
        errors['quaternion_norm'] += 1
    stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
    pos = [p.x, p.y, p.z]
    if first_stamp is None:
        first_stamp, first_pos = stamp, pos
    if last_stamp is not None:
        if stamp <= last_stamp:
            errors['nonmonotonic_odom'] += 1
        max_gap = max(max_gap, stamp-last_stamp)
    last_stamp, last_pos, last_odom = stamp, pos, msg
    max_speed = max(max_speed, math.sqrt(v.x*v.x+v.y*v.y+v.z*v.z))
    max_radius = max(max_radius, math.dist(first_pos, pos))
    trajectory.append([stamp, *pos, q.x,q.y,q.z,q.w, v.x,v.y,v.z])


def cloud(msg):
    counts['filtered_cloud'] += 1
    if msg.header.frame_id != 'aft_mapped':
        errors['cloud_frame'] += 1
    if not msg.width:
        errors['empty_cloud'] += 1
    if last_odom:
        a, b = msg.header.stamp, last_odom.header.stamp
        if abs(a.sec-b.sec+(a.nanosec-b.nanosec)*1e-9) > 0.12:
            errors['cloud_odom_dt'] += 1


def tf(msg):
    for t in msg.transforms:
        if t.header.frame_id == 'camera_init' and t.child_frame_id == 'aft_mapped':
            counts['matching_tf'] += 1


def count(name):
    def cb(msg):
        counts[name] += 1
    return cb


subs = [node.create_subscription(Odometry, '/aft_mapped_to_init', odom, qos_profile_sensor_data),
        node.create_subscription(PointCloud2, '/livox/lidar_filtered', cloud, qos_profile_sensor_data),
        node.create_subscription(TFMessage, '/tf', tf, qos_profile_sensor_data),
        node.create_subscription(GridMap, '/dino_gridmap', count('dino_gridmap'), qos_profile_sensor_data),
        node.create_subscription(GridMap, '/shortrange_costmap', count('costmap'), qos_profile_sensor_data)]
log = (out/'launch.log').open('w')
proc = subprocess.Popen(['/home/zenith/super_lio_ws/run_salon_bag.sh', *args.launch_args],
                        stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
start = time.monotonic()
next_report = 20
try:
    while time.monotonic()-start < args.seconds:
        rclpy.spin_once(node, timeout_sec=0.2)
        elapsed = time.monotonic()-start
        if elapsed >= next_report:
            print(json.dumps({'elapsed': round(elapsed), 'counts': counts, 'errors': errors}), flush=True)
            next_report += 20
        if proc.poll() is not None:
            errors['launch_exited_early'] += 1
            break
finally:
    proc.send_signal(signal.SIGINT) if proc.poll() is None else None
    try:
        proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=10)
    log.close()
    node.destroy_node()
    rclpy.shutdown()
summary = {'counts': dict(counts), 'errors': dict(errors), 'first_stamp': first_stamp,
           'last_stamp': last_stamp, 'sensor_span_seconds': last_stamp-first_stamp if last_stamp else 0,
           'first_position': first_pos, 'last_position': last_pos, 'max_speed_mps': max_speed,
           'max_radius_m': max_radius, 'max_odom_gap_seconds': max_gap,
           'ros_domain_id': os.environ['ROS_DOMAIN_ID'], 'launch_args': args.launch_args}
(out/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
(out/'trajectory.csv').write_text('timestamp,x,y,z,qx,qy,qz,qw,vx_body,vy_body,vz_body\n' +
                                '\n'.join(','.join(map(str,row)) for row in trajectory)+'\n')
print(json.dumps(summary, indent=2), flush=True)
required = ['odom','filtered_cloud','matching_tf']
if 'mapping:=false' not in args.launch_args:
    required.append('dino_gridmap')
if 'cost:=false' not in args.launch_args:
    required.append('costmap')
raise SystemExit(0 if not errors and all(counts[k] > 20 for k in required) else 1)
