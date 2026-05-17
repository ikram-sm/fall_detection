import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():
    slam_dir = get_package_share_directory('robot_slam')

    slam_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(slam_dir, 'launch', 'mapping.launch.py')),
        launch_arguments={
            'use_sim_time': 'true',
            'slam_mode': 'mapping',
            'use_saved_map': 'false',
        }.items(),
    )

    autonomous_mapper = Node(
        package='robot_nav',
        executable='autonomous_mapper.py',
        name='autonomous_mapper',
        output='screen',
    )

    return LaunchDescription([
        slam_launch,
        TimerAction(period=10.0, actions=[autonomous_mapper]),
    ])