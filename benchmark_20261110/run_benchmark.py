#!/usr/bin/env python3
"""Sequential whole-bag benchmark of the currently installed LIO backends."""
import collections, csv, hashlib, json, math, os, platform, signal, subprocess, time
from pathlib import Path
import psutil
import rclpy
from rclpy.qos import qos_profile_sensor_data
from rosgraph_msgs.msg import Clock
from nav_msgs.msg import Odometry
from livox_interfaces.msg import CustomMsg

ROOT=Path(__file__).resolve().parent
BAG=Path('/home/zenith/ros2bag/260811_132420_sensor')
os.environ['ROS_DOMAIN_ID']='72'
rclpy.init(args=[])
node=rclpy.create_node('lio_resource_benchmark')
state={}
def reset():
 state.clear();state.update(clock=None, lidar=0, odom=0, invalid=0, last_arrival=None, first_arrival=None, arrivals=[], poses=[], stamps=[], max_gap=0, lidar_times=[])
def clock_cb(msg):
 state['clock']=msg.clock.sec+msg.clock.nanosec*1e-9
 if 'clock_zero' not in state: state['clock_zero']=state['clock']
def lidar_cb(msg):
 state['lidar']+=1
 # Raw subscription avoids constructing thousands of CustomPoint Python objects.
def odom_cb(msg):
 t=time.monotonic();p=msg.pose.pose.position;q=msg.pose.pose.orientation;v=msg.twist.twist.linear
 vals=[p.x,p.y,p.z,q.x,q.y,q.z,q.w,v.x,v.y,v.z]
 if not all(map(math.isfinite,vals)):state['invalid']+=1
 state['odom']+=1
 if state['last_arrival'] is not None:state['max_gap']=max(state['max_gap'],t-state['last_arrival'])
 if state['first_arrival'] is None:state['first_arrival']=t
 state['last_arrival']=t;state['arrivals'].append(t)
 stamp=msg.header.stamp.sec+msg.header.stamp.nanosec*1e-9
 state['stamps'].append(stamp);state['poses'].append([stamp,*vals])
subs=[node.create_subscription(Clock,'/clock',clock_cb,qos_profile_sensor_data),node.create_subscription(CustomMsg,'/livox/lidar',lidar_cb,qos_profile_sensor_data,raw=True),node.create_subscription(Odometry,'/aft_mapped_to_init',odom_cb,qos_profile_sensor_data)]

def thermal():
 out={}
 for p in Path('/sys/class/thermal').glob('thermal_zone*'):
  try:out[(p/'type').read_text().strip()]=float((p/'temp').read_text())/1000
  except (OSError,ValueError,TypeError):pass
 return out

def frequencies():
 try:return psutil.cpu_freq(percpu=True)
 except (OSError,ValueError,TypeError):return []

def stop(p):
 if p is None or p.poll() is not None:return
 p.send_signal(signal.SIGINT)
 try:p.wait(timeout=10)
 except subprocess.TimeoutExpired:
  os.killpg(p.pid,signal.SIGTERM);p.wait(timeout=10)

def spin(seconds):
 end=time.monotonic()+seconds
 while time.monotonic()<end:rclpy.spin_once(node,timeout_sec=.05)

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
fastcfg='/home/zenith/fast_ws/src/FAST-LIVO2/config/rough_260623.yaml'
camcfg='/home/zenith/fast_ws/src/FAST-LIVO2/config/camera_d435i.yaml'
supercfg='/home/zenith/super_lio_ws/src/super_lio/config/salon_260811.yaml'
fastbin='/home/zenith/fast_ws/install/fast_livo/lib/fast_livo/fastlivo_mapping'
superbin='/home/zenith/super_lio_ws/install/super_lio/lib/super_lio/super_lio_node'
metadata={'date':'2026-11-10','device':Path('/proc/device-tree/model').read_bytes().decode().strip('\0'),'power_mode':subprocess.getoutput('nvpmodel -q'),'logical_cpus':psutil.cpu_count(),'physical_memory_bytes':psutil.virtual_memory().total,'platform':platform.platform(),'bag':str(BAG),'bag_duration_s':311.886431098,'expected_lidar_scans':3118,'ros_domain_id':72,'playback_rate':1.0,'sample_period_s':1.0,'steady_window_bag_s':[10,310],'profiling':'Built-in stage timers enabled for both; FAST logs per scan, Super aggregates at exit. Stage durations are wall time, process CPU sums all threads.', 'order':['super_lio','fast_livo_no_camera'],'scope':'Backend process only, including its internal threads, middleware, preprocessing, mapping, and publishing; excluding player, observer, Salon, RViz and converter. Current deployed configurations; not equalized solver/map parameters. One full replay per backend.','config_sha256':{p:digest(p) for p in [fastcfg,camcfg,supercfg]},'binary_sha256':{p:digest(p) for p in [fastbin,superbin]},'initial_temperature_c':thermal()}
(ROOT/'metadata.json').write_text(json.dumps(metadata,indent=2)+'\n')
configs=[('fast_livo_no_camera',[fastbin,'--ros-args','--params-file',fastcfg,'--params-file',camcfg,'-p','use_sim_time:=true','-p','common.img_en:=0','-p','debug.runtime_log_en:=true','-p','debug.file_log_en:=false']),('super_lio',[superbin,'--ros-args','--params-file',supercfg,'-p','lio.eva.timer:=true','-r','/lio/odom:=/aft_mapped_to_init','-r','/lio/path:=/path','-r','/lio/cloud_world:=/cloud_registered'])]
configs.reverse()  # Reverse the November 3 order.
results=[]
for label,cmd in configs:
 reset();out=ROOT/label;out.mkdir(exist_ok=True)
 for source in [fastcfg,camcfg,supercfg]:(out/Path(source).name).write_bytes(Path(source).read_bytes())
 log=(out/'backend.log').open('w');blog=(out/'player.log').open('w');tlog=(out/'tegrastats.log').open('w')
 proc=player=tegra=None
 samples=[]
 try:
  proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
  monitored=psutil.Process(proc.pid)
  spin(6)
  if proc.poll() is not None:raise RuntimeError(f'{label} exited before playback: {proc.returncode}')
  print(json.dumps({'stage':'playing','backend':label,'pid':proc.pid}),flush=True)
  tegra=subprocess.Popen(['tegrastats','--interval','1000'],stdout=tlog,stderr=subprocess.STDOUT,start_new_session=True)
  monitored.cpu_percent(None);psutil.cpu_percent(None)
  initial_cpu=sum(monitored.cpu_times()[:2]);start=time.monotonic();prev_t=start;prev_odom=state['odom'];prev_lidar=state['lidar']
  player=subprocess.Popen(['ros2','bag','play',str(BAG),'--clock','100','--delay','5','--rate','1.0','--disable-loan-message','--topics','/livox/lidar','/livox/imu'],stdout=blog,stderr=subprocess.STDOUT,start_new_session=True)
  sample_due=start+1;report_due=start+30
  ended=None
  while True:
   rclpy.spin_once(node,timeout_sec=.02);now=time.monotonic()
   if proc.poll() is not None:raise RuntimeError(f'{label} backend died: {proc.returncode}')
   if now>=sample_due:
    ct=monitored.cpu_times();rss=monitored.memory_info().rss;temps=thermal();freq=frequencies()
    bag_s=state['clock']-state.get('clock_zero',state['clock']) if state['clock'] is not None else None
    sample={'wall_s':now-start,'bag_s':bag_s,'cpu_pct':monitored.cpu_percent(None),'cpu_s':ct.user+ct.system-initial_cpu,'rss_mib':rss/1048576,'threads':monitored.num_threads(),'system_cpu_pct':psutil.cpu_percent(None),'available_mib':psutil.virtual_memory().available/1048576,'swap_used_mib':psutil.swap_memory().used/1048576,'cpu_freq_mhz':sum(f.current for f in freq)/len(freq) if freq else None,'cpu_temp_c':temps.get('cpu-thermal',temps.get('CPU-therm',max(temps.values(),default=0))),'odom_count':state['odom'],'lidar_count':state['lidar'],'odom_hz':(state['odom']-prev_odom)/(now-prev_t),'lidar_hz':(state['lidar']-prev_lidar)/(now-prev_t)}
    samples.append(sample);prev_t=now;prev_odom=state['odom'];prev_lidar=state['lidar'];sample_due=now+1
   if now>=report_due:
    print(json.dumps({'backend':label,'elapsed_s':round(now-start),'bag_s':round(bag_s or 0),'odom':state['odom'],'lidar':state['lidar'],'cpu_pct':samples[-1]['cpu_pct'],'rss_mib':round(samples[-1]['rss_mib'],1)}),flush=True);report_due=now+30
   if player.poll() is not None:
    if player.returncode!=0:raise RuntimeError(f'player exited {player.returncode}')
    if ended is None:ended=now
    if now-ended>=3:break
   if now-start>355:raise RuntimeError('playback timeout')
  result={'backend':label,'command':cmd,'pid':proc.pid,'wall_s':time.monotonic()-start,'player_exit_code':player.returncode,'received_lidar':state['lidar'],'received_odom':state['odom'],'invalid_odom':state['invalid'],'first_stamp':state['stamps'][0] if state['stamps'] else None,'last_stamp':state['stamps'][-1] if state['stamps'] else None,'max_odom_arrival_gap_s':state['max_gap'],'total_cpu_s':sum(monitored.cpu_times()[:2])-initial_cpu,'all_outputs_hz':(state['odom']-1)/(state['last_arrival']-state['first_arrival']) if state['odom']>1 else 0,'end_temperature_c':thermal()}
  (out/'result.json').write_text(json.dumps(result,indent=2)+'\n');results.append(result)
  if samples:
   with (out/'samples.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(samples[0]));w.writeheader();w.writerows(samples)
  with (out/'trajectory.csv').open('w') as f:
   w=csv.writer(f);w.writerow(['stamp','x','y','z','qx','qy','qz','qw','vx','vy','vz']);w.writerows(state['poses'])
  print(json.dumps({'stage':'completed',**result}),flush=True)
 finally:
  stop(player);stop(proc);stop(tegra);log.close();blog.close();tlog.close()
 # Same settle time for clock discovery, shutdown and temperature between processes.
 spin(10)
(ROOT/'results.json').write_text(json.dumps(results,indent=2)+'\n')
node.destroy_node();rclpy.shutdown()
if any(r['invalid_odom'] or r['received_lidar']!=3118 or r['received_odom']<3000 for r in results):raise SystemExit(1)
