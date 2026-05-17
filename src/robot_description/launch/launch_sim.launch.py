import os
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
from launch.substitutions import LaunchConfiguration
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
  # get launch directory
  bringup_dir = get_package_share_directory('robot_description')
  world_file_path = os.path.join(bringup_dir, 'models', 'myWorld', 'boxes_world.sdf')
  
  # launch gazebo
  gazebo_launch_path = os.path.join(bringup_dir, 'launch', 'gazebo.launch.py')
  world_file_arg = LaunchConfiguration('world', default=world_file_path)
  gazebo_launch = IncludeLaunchDescription(
    PythonLaunchDescriptionSource(gazebo_launch_path),
    launch_arguments={'world': world_file_arg}.items()
  )
  
  # launch rviz
  rviz_config_file_path = os.path.join(bringup_dir, 'rviz', 'sim_map.config.rviz')
  rviz_config_file_arg = LaunchConfiguration('rviz_config_file',
                                             default=rviz_config_file_path)
  
  rviz_launch_path = os.path.join(bringup_dir, 'launch', 'rviz.launch.py')
  rviz_launch = IncludeLaunchDescription(
    PythonLaunchDescriptionSource(rviz_launch_path),
    launch_arguments={'rviz_config_file':rviz_config_file_arg}.items()
  )
  
  return LaunchDescription([
    gazebo_launch,
    TimerAction(period=4.0, actions=[rviz_launch])
  ])
