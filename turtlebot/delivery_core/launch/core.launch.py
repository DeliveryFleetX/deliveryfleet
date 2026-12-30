"""core_node 를 config/core.yaml 설정으로 실행한다."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    default_config = os.path.join(
        get_package_share_directory('delivery_core'), 'config', 'core.yaml')

    return LaunchDescription([
        DeclareLaunchArgument('config', default_value=default_config,
                              description='core_node 설정 파일 (절대 경로)'),
        Node(package='delivery_core', executable='core_node', name='core_node',
             parameters=[LaunchConfiguration('config')], output='screen'),
    ])
