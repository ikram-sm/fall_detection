from launch import LaunchDescription
from launch.conditions import IfCondition
from launch.actions import ExecuteProcess, IncludeLaunchDescription, TimerAction
from launch.actions import DeclareLaunchArgument
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch.substitutions import LaunchConfiguration
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    use_localization = LaunchConfiguration("use_localization")

    # Stop old Gazebo / RViz / localization nodes to avoid duplicate publishers.
    cleanup = ExecuteProcess(
        cmd=[
            "bash",
            "-c",
            "pkill -x gzserver || true; "
            "pkill -x gzclient || true; "
            "pkill -x rviz2 || true; "
            "pkill -x map_server || true; "
            "pkill -x amcl || true; "
            "pkill -x controller_server || true; "
            "pkill -x planner_server || true; "
            "pkill -x smoother_server || true; "
            "pkill -x behavior_server || true; "
            "pkill -x bt_navigator || true; "
            "pkill -x waypoint_follower || true; "
            "pkill -x velocity_smoother || true; "
            "pkill -x lifecycle_manager || true; "
            "pkill -x async_slam_toolbox_node || true; "
            "fuser -k 11345/tcp 2>/dev/null || true; "
            "sleep 2",
        ],
        output="screen",
    )

    sim_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution(
                [FindPackageShare("robot_description"), "launch", "launch_sim.launch.py"]
            )
        )
    )

    amcl_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution(
                [FindPackageShare("robot_slam"), "launch", "amcl.launch.py"]
            )
        ),
        condition=IfCondition(use_localization),
        launch_arguments={"use_sim_time": "true"}.items(),
    )

    navigation_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution(
                [FindPackageShare("robot_nav"), "launch", "navigation_launch.py"]
            )
        ),
        launch_arguments={
            "use_sim_time": "true",
            "autostart": "true",
            "params_file": "/home/korit/ROS2_4wheel_autonomous_robot/src/robot_nav/config/nav2_params.yaml",
        }.items(),
    )

    use_localization_arg = DeclareLaunchArgument(
        "use_localization",
        default_value="true",
        description="Start map_server + AMCL after simulation startup",
    )

    return LaunchDescription(
        [
            use_localization_arg,
            cleanup,
            TimerAction(period=2.0, actions=[sim_launch]),
            TimerAction(period=12.0, actions=[amcl_launch]),
            TimerAction(period=18.0, actions=[navigation_launch]),
        ]
    )
