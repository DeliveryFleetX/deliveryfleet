"""라이다 단독 실행 (로봇 없이 가능). 기종과 포트는 config/robot.yaml 의 lidar 에서 정한다."""
from delivery_bringup.config import (declare_rviz, in_namespace, lidar_actions, load_config,
                                     selected_lidar)
from launch import LaunchDescription
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    config = load_config()
    driver = selected_lidar(config)
    # mount 가 있으면 base_link -> 라이다 TF 가 나오므로 base_link 기준으로 본다
    fixed_frame = 'base_link' if driver.get('mount') else driver['frame_id']

    return LaunchDescription([
        declare_rviz(config),
        *in_namespace(config, [
            *lidar_actions(config),
            Node(
                package='rviz2',
                executable='rviz2',
                arguments=['-f', fixed_frame],
                condition=IfCondition(LaunchConfiguration('rviz'))),
        ]),
    ])
