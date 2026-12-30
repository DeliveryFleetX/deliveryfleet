"""엘리베이터 안에서 문이 완전히 열리면 목적지로 이동한다. Nav2 가 켜져 있어야 한다.

좌표는 config/elevator.yaml 에 적거나 실행할 때 준다. 둘 다 있으면 실행할 때 준 값을 쓴다.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

COORDINATES = {
    'goal_x': '목적지 x (m)',
    'goal_y': '목적지 y (m)',
    'goal_yaw': '목적지에서 바라볼 방향 (rad)',
    'door_x1': '문 한쪽 끝 x (m)',
    'door_y1': '문 한쪽 끝 y (m)',
    'door_x2': '문 반대쪽 끝 x (m)',
    'door_y2': '문 반대쪽 끝 y (m)',
}


def elevator_exit(context):
    values = {name: LaunchConfiguration(name).perform(context) for name in COORDINATES}
    given = {name: float(value) for name, value in values.items() if value}
    return [Node(package='delivery_core', executable='elevator_exit_node',
                 name='elevator_exit_node', output='screen',
                 parameters=[LaunchConfiguration('config'), given])]


def generate_launch_description():
    default_config = os.path.join(
        get_package_share_directory('delivery_core'), 'config', 'elevator.yaml')

    return LaunchDescription([
        DeclareLaunchArgument('config', default_value=default_config,
                              description='설정 파일 (절대 경로)'),
        *[DeclareLaunchArgument(name, default_value='',
                                description=f'{text}. 비우면 설정 파일 값')
          for name, text in COORDINATES.items()],
        OpaqueFunction(function=elevator_exit),
    ])
