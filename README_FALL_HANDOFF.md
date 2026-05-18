# ROS 2 Fall Handoff

Branch: `ros_fall`

## Problem

The full simulation and navigation flow was unstable because Nav2 was started without the correct parameter wiring. The controller fell back to default values and failed with `No critics defined for FollowPath`. RViz also had multiple launch entry points, which made the workflow confusing.

## Solution

- `restart_sim_with_map.launch.py` now launches the full stack cleanly.
- The Nav2 params file is passed directly into `navigation_launch.py`.
- RViz launch files now default to the navigation config.
- Old redundant launch wrappers were removed.
- The controller now loads the DWB critics correctly and the lifecycle manager reaches `active`.

## Main launch command

```bash
source /opt/ros/humble/setup.bash
source /home/korit/ROS2_4wheel_autonomous_robot/install/setup.bash
ros2 launch robot_nav restart_sim_with_map.launch.py use_localization:=true
```

## Rebuild if needed

```bash
cd /home/korit/ROS2_4wheel_autonomous_robot
colcon build --symlink-install --packages-select robot_nav robot_description robot_slam
source install/setup.bash
```

## Files to continue from

- [robot_nav/launch/restart_sim_with_map.launch.py](src/robot_nav/launch/restart_sim_with_map.launch.py)
- [robot_nav/config/nav2_params.yaml](src/robot_nav/config/nav2_params.yaml)
- [robot_description/launch/launch_sim.launch.py](src/robot_description/launch/launch_sim.launch.py)
- [robot_description/launch/rviz.launch.py](src/robot_description/launch/rviz.launch.py)
- [robot_description/rviz/nav.config.rviz](src/robot_description/rviz/nav.config.rviz)
- [robot_slam/launch/amcl.launch.py](src/robot_slam/launch/amcl.launch.py)

## What to check next

1. `/navigate_to_pose` exists after launching.
2. `/plan` is visible in RViz.
3. If behavior needs tuning, edit [robot_nav/config/nav2_params.yaml](src/robot_nav/config/nav2_params.yaml).