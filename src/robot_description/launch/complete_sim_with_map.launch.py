#!/usr/bin/env python3

import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
import signal
import sys

def generate_launch_description():
    """
    Complete launch file that includes:
    1. Gazebo simulation
    2. Map server
    3. Navigation stack
    4. Rviz visualization
    """
    
    robot_description_dir = get_package_share_directory('robot_description')
    robot_nav_dir = get_package_share_directory('robot_nav')
    
    # Map file path
    map_file = '/home/korit/ROS2_4wheel_autonomous_robot/src/robot_slam/maps/sdf_generated_map.yaml'
    
    # Launch Gazebo + Rviz simulation
    launch_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(robot_description_dir, 'launch', 'launch_sim.launch.py')
        )
    )
    
    # Map server node - load the generated map
    map_server = Node(
        package='nav2_map_server',
        executable='map_server',
        name='map_server',
        parameters=[{
            'yaml_filename': map_file,
            'use_sim_time': True,
        }],
        remappings=[],
        output='screen'
    )
    
    # Navigation launch - with slight delay to ensure map is loaded
    launch_nav = TimerAction(
        period=8.0,
        actions=[
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    os.path.join(robot_nav_dir, 'launch', 'navigation_launch.py')
                ),
                launch_arguments={
                    'use_sim_time': 'true'
                }.items()
            )
        ]
    )
    
    return LaunchDescription([
        launch_sim,
        map_server,
        launch_nav
    ])

if __name__ == '__main__':
    generate_launch_description()
