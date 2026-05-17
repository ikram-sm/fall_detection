#!/bin/bash

# Kill all existing ROS processes
pkill -9 -f "gzserver|gzclient|rviz2|ros2" || true
sleep 2

# Setup environment
cd /home/korit/ROS2_4wheel_autonomous_robot
source /opt/ros/humble/setup.bash
source install/setup.bash

echo "========== Launching Gazebo Simulation =========="
ros2 launch robot_description launch_sim.launch.py &
GAZEBO_PID=$!
sleep 5

echo "========== Launching Map Server =========="
ros2 run nav2_map_server map_server --ros-args -p yaml_filename:=/home/korit/ROS2_4wheel_autonomous_robot/src/robot_slam/maps/sdf_generated_map.yaml &
MAP_SERVER_PID=$!
sleep 3

echo "========== Launching Navigation Stack =========="
ros2 launch robot_nav navigation_launch.py use_sim_time:=true &
NAV_PID=$!

# Keep running
wait
