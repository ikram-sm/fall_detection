#!/usr/bin/env python3

import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import ExecuteProcess, TimerAction
from launch_ros.actions import Node
from launch.substitutions import LaunchConfiguration

def generate_launch_description():
    pkg_dir = get_package_share_directory('robot_description')
    pkg_nav = get_package_share_directory('robot_nav')
    map_path = os.path.expanduser('~/ROS2_4wheel_autonomous_robot/src/robot_slam/maps/sdf_generated_map.yaml')
    rviz_config = os.path.join(pkg_dir, 'rviz/sim_map.config.rviz')
    world_file = os.path.join(pkg_dir, 'models/myWorld/boxes_world.sdf')
    urdf_file = os.path.join(pkg_dir, 'models/myCar/BMW.urdf')

    # 1. Robot state publisher
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        arguments=[urdf_file],
        output='screen'
    )

    # 2. Gazebo server (headless)
    gazebo_server = ExecuteProcess(
        cmd=['gzserver', world_file, 
             '-s', 'libgazebo_ros_init.so',
             '-s', 'libgazebo_ros_factory.so',
             '-s', 'libgazebo_ros_force_system.so'],
        output='screen'
    )

    # 3. Spawn robot
    spawn_entity = ExecuteProcess(
        cmd=['ros2', 'run', 'gazebo_ros', 'spawn_entity.py',
             '-topic', 'robot_description',
             '-entity', 'BMW'],
        output='screen'
    )

    # 4. Map server (will be activated via lifecycle manager)
    map_server = Node(
        package='nav2_map_server',
        executable='map_server',
        parameters=[{'yaml_filename': map_path}],
        output='screen'
    )

    # 5. Lifecycle manager for map server
    lifecycle_manager_map = Node(
        package='nav2_lifecycle_manager',
        executable='lifecycle_manager_standalone',
        name='lifecycle_manager_map',
        output='screen',
        parameters=[
            {'autostart': True},
            {'node_names': ['map_server']}
        ]
    )

    # 6. Rviz2
    rviz = ExecuteProcess(
        cmd=['rviz2', '-d', rviz_config],
        output='screen'
    )

    # 7. Navigation launch (delayed to let map server start)
    nav_launch = TimerAction(
        period=5.0,
        actions=[
            ExecuteProcess(
                cmd=['ros2', 'launch', 'robot_nav', 'navigation_launch.py',
                     'use_sim_time:=true'],
                output='screen'
            )
        ]
    )

    ld = LaunchDescription([
        robot_state_publisher,
        gazebo_server,
        TimerAction(period=2.0, actions=[spawn_entity]),
        map_server,
        lifecycle_manager_map,
        rviz,
        nav_launch
    ])

    return ld
