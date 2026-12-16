"""Read-only, raw CDR ROS 2 subscriptions -> one timed SQLite3 rosbag2. No publishers or RPCs."""
import time,os,json,signal,threading,shutil,collections,yaml,datetime,gc
from pathlib import Path
import rclpy, rosbag2_py as rb
from rclpy.signals import SignalHandlerOptions
from rclpy.qos import QoSProfile, ReliabilityPolicy,DurabilityPolicy
from rosidl_runtime_py.utilities import get_message
D=Path(os.environ['D']); bag=D/'bag_static_120s'
assert not bag.exists() and shutil.disk_usage(D).free>10*1024**3
selected=json.loads((D/'selected_topics.json').read_text())
g=json.loads((D/'publishers.json').read_text())
assert all(t.startswith('/') and ty.split('/')[-1] in ('PointCloud2','LaserScan','MultiEchoLaserScan','Imu','IMUState','BmsState','HandState','LowState','MotorState','MainBoardState','SportModeState','Odometry','TFMessage') for t,ty in selected.items())
classes={t:get_message(ty) for t,ty in selected.items()}
rclpy.init(args=[],signal_handler_options=SignalHandlerOptions.NO)
n=rclpy.create_node('g1_static_readonly_recorder',enable_rosout=False,start_parameter_services=False)
time.sleep(2)
count=collections.Counter(); warm=collections.Counter(); capture=False; stop=False; stopped_ns=None; subscriptions=[]
def handler(sig,frame):
 global stop,stopped_ns
 stopped_ns=time.monotonic_ns(); stop=True
signal.signal(signal.SIGINT,handler)
def callback(t):
 def observe(raw):
  if not capture:
   warm[t]+=1
   return
  if stop or time.monotonic_ns()>=deadline:return
  ts=time.time_ns()
  writer.write(t,raw,ts)
  count[t]+=1
 return observe
def sub(t):
 sticky=t=='/tf_static' or all(p['qos'][1]=='TRANSIENT_LOCAL' for p in g[t]['pubs'])
 reliable=sticky or (t.startswith('/utlidar/') and all(p['qos'][0]=='RELIABLE' for p in g[t]['pubs']))
 qos=QoSProfile(depth=40 if selected[t].endswith('PointCloud2') else 256,reliability=ReliabilityPolicy.RELIABLE if reliable else ReliabilityPolicy.BEST_EFFORT,durability=DurabilityPolicy.TRANSIENT_LOCAL if sticky else DurabilityPolicy.VOLATILE)
 subscriptions.append(n.create_subscription(classes[t],t,callback(t),qos,raw=True))
for t in selected:
 if t!='/tf_static':sub(t)
t0=time.monotonic()
while time.monotonic()-t0<1.6:rclpy.spin_once(n,timeout_sec=.03)
required=['/lowstate','/secondary_imu','/utlidar/cloud_livox_mid360','/utlidar/imu_livox_mid360','/tf']
print('Publisher readiness (before timed bag):', {t:warm[t] for t in required},flush=True)
assert all(warm[t]>0 for t in required)
writer=rb.SequentialWriter()
writer.open(rb.StorageOptions(uri=str(bag),storage_id='sqlite3'),rb.ConverterOptions('cdr','cdr'))
inf={'sec':9223372036,'nsec':854775807}
for t,ty in selected.items():
 profiles=[dict(history=1,depth=100 if t=='/tf_static' else 10,reliability=1 if pub['qos'][0]=='RELIABLE' else 2,durability=1 if pub['qos'][1]=='TRANSIENT_LOCAL' else 2,deadline=inf.copy(),lifespan=inf.copy(),liveliness=1,liveliness_lease_duration=inf.copy(),avoid_ros_namespace_conventions=False) for pub in g[t]['pubs']]
 writer.create_topic(rb.TopicMetadata(name=t,type=ty,serialization_format='cdr',offered_qos_profiles=yaml.safe_dump(profiles,sort_keys=False)))
def finish():
 time.sleep(max(0,(deadline-time.monotonic_ns())/1e9))
 os.kill(os.getpid(),signal.SIGINT)
timer=threading.Thread(target=finish,daemon=True)
sub('/tf_static')
start_ns=time.monotonic_ns();deadline=start_ns+120_000_000_000;wall=time.time_ns();capture=True
timer.start()
print('BEGIN',datetime.datetime.now().astimezone().isoformat(),'deadline_ns',deadline,flush=True)
check=1
try:
 while not stop:
  rclpy.spin_once(n,timeout_sec=.02)
  elapsed=(time.monotonic_ns()-start_ns)/1e9
  if elapsed>=check:
   print('elapsed %.3f messages %d lidar %d lidar_imu %d lowstate %d tf %d tf_static %d'%(elapsed,sum(count.values()),count['/utlidar/cloud_livox_mid360'],count['/utlidar/imu_livox_mid360'],count['/lowstate'],count['/tf'],count['/tf_static']),flush=True)
   check=15 if check==1 else check+15
finally:
 capture=False
 finished=time.time_ns()
 del writer
 gc.collect()
 n.destroy_node();rclpy.shutdown()
 timing=dict(start_unix_ns=wall,finished_unix_ns=finished,start_monotonic_ns=start_ns,deadline_monotonic_ns=deadline,signal_monotonic_ns=stopped_ns,signal='SIGINT' if stopped_ns else None,duration_to_signal_s=(stopped_ns-start_ns)/1e9 if stopped_ns else None,counts={k:count[k] for k in selected})
 with open(D/'record_timing.json','x') as f:json.dump(timing,f,indent=2)
 print('CLOSED',datetime.datetime.now().astimezone().isoformat(),timing,flush=True)
