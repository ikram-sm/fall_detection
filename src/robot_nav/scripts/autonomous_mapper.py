#!/usr/bin/env python3

import math
import time

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node


class AutonomousMapper(Node):
    def __init__(self):
        super().__init__('autonomous_mapper')
        self.publisher = self.create_publisher(Twist, '/cmd_vel', 10)

    def stop(self):
        message = Twist()
        self.publisher.publish(message)

    def drive(self, linear_x=0.0, angular_z=0.0, duration=1.0, rate_hz=20):
        message = Twist()
        message.linear.x = float(linear_x)
        message.angular.z = float(angular_z)

        step_duration = 1.0 / rate_hz
        iterations = max(1, int(duration * rate_hz))
        for _ in range(iterations):
            self.publisher.publish(message)
            time.sleep(step_duration)
        self.stop()
        time.sleep(0.4)


def main():
    rclpy.init()
    node = AutonomousMapper()

    node.get_logger().info('Waiting before starting autonomous mapping route')
    time.sleep(5.0)

    forward_speed = 0.18
    turn_speed = 0.55
    side_length = 2.0
    turn_duration = (math.pi / 2.0) / turn_speed

    for loop_index in range(2):
        node.get_logger().info(f'Starting mapping loop {loop_index + 1}')
        for _ in range(4):
            node.drive(linear_x=forward_speed, duration=side_length / forward_speed)
            node.drive(angular_z=turn_speed, duration=turn_duration)

    node.stop()
    node.get_logger().info('Autonomous mapping route completed')
    rclpy.shutdown()


if __name__ == '__main__':
    main()