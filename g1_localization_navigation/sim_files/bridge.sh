#!/usr/bin/env bash
set -e
base=$(cd "$(dirname "$0")" && pwd)/bridge
export LD_LIBRARY_PATH="$base/lib:$HOME/.local/opt/gazebo-fortress/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
exec "$base/parameter_bridge" '/clock@rosgraph_msgs/msg/Clock[ignition.msgs.Clock' '/odom@nav_msgs/msg/Odometry[ignition.msgs.Odometry' '/tf@tf2_msgs/msg/TFMessage[ignition.msgs.Pose_V' '/scan@sensor_msgs/msg/LaserScan[ignition.msgs.LaserScan' '/cmd_vel@geometry_msgs/msg/Twist]ignition.msgs.Twist'
