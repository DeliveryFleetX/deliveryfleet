"""cartographer 로 지도를 만든다. /scan, /odom 과 odom -> base_footprint TF 가 필요하다.

LDS-03 은 스캔마다 점 개수가 달라 slam_toolbox 가 스캔을 버리므로, 라이다와 상관없이 cartographer 를 쓴다.
"""
import os

from delivery_bringup.config import (declare_rviz, declare_use_sim_time, in_namespace,
                                     include_launch, load_config, rviz_action, share)
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration


def cartographer(context):
    """cartographer 는 설정 파일을 폴더와 파일 이름으로 나눠 받으므로 실행 시점에 params_file 을 나눈다."""
    params_file = LaunchConfiguration('params_file').perform(context)
    return [include_launch('turtlebot3_cartographer', 'cartographer.launch.py', {
        'use_sim_time': LaunchConfiguration('use_sim_time'),
        'use_rviz': 'false',   # RViz 는 아래 rviz_action 이 띄운다
        'cartographer_config_dir': os.path.dirname(params_file),
        'configuration_basename': os.path.basename(params_file),
    })]


def generate_launch_description():
    config = load_config()
    params_file = config['slam']['params_file'] or share(
        'turtlebot3_cartographer', 'config', 'turtlebot3_lds_2d.lua')

    return LaunchDescription([
        declare_use_sim_time(config),
        declare_rviz(config),
        DeclareLaunchArgument('params_file', default_value=params_file),

        *in_namespace(config, [OpaqueFunction(function=cartographer)]),
        rviz_action(config, LaunchConfiguration('use_sim_time')),
    ])
