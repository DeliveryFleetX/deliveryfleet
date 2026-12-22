"""Gazebo 에 TurtleBot3 를 띄운다. 맵과 시작 위치는 delivery_bringup 의 robot.yaml 에서 정한다.

DELIVERY_PROFILE 과 상관없이 항상 sim 프로필로 읽는다.
"""
from delivery_bringup.config import include_from_config, load_config
from launch import LaunchDescription
from launch.actions import LogInfo, SetEnvironmentVariable


def generate_launch_description():
    config = load_config(profile='sim')

    warnings = []
    if config['namespace']:
        warnings.append(LogInfo(msg='[delivery_sim] 시뮬레이션은 namespace 를 지원하지 않아 무시합니다.'))

    return LaunchDescription([
        *warnings,
        SetEnvironmentVariable('TURTLEBOT3_MODEL', config['robot_model']),
        *include_from_config(config['simulation']),
    ])
