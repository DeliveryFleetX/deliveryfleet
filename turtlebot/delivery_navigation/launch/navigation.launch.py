"""저장된 지도로 Nav2(AMCL 포함)를 실행한다.

지도는 map:=<이름 또는 경로>. 이름은 config/robot.yaml 의 maps.files 에 등록한다.
"""
from delivery_bringup.config import (declare_rviz, declare_use_sim_time, include_launch,
                                     load_config, resolve_map, rviz_action, share,
                                     to_launch_value)
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import SetRemap


def default_nav2_params(robot_model):
    """TurtleBot3 용 Nav2 파라미터 경로.

    Jazzy 의 TurtleBot3 는 cmd_vel 을 TwistStamped 로 받는다.
    nav2_bringup 기본 파라미터로는 움직이지 않으므로
    enable_stamped_cmd_vel 이 켜진 turtlebot3_navigation2 파라미터를 쓴다.
    """
    return share('turtlebot3_navigation2', 'param', robot_model + '.yaml')


def nav2(context, config):
    """map 인자를 실행 시점에 실제 파일 경로로 바꿔 Nav2 를 띄운다."""
    namespace = config['namespace']
    bringup = include_launch('nav2_bringup', 'bringup_launch.py', {
        'map': resolve_map(config, LaunchConfiguration('map').perform(context)),
        'use_sim_time': LaunchConfiguration('use_sim_time'),
        'params_file': LaunchConfiguration('params_file'),
        # Nav2 가 namespace 와 TF 이름 바꾸기를 직접 처리한다
        'namespace': namespace,
        'use_namespace': to_launch_value(bool(namespace)),
    })
    if not namespace:
        return [bringup]
    # TurtleBot3 파라미터의 라이다 토픽은 /scan 으로 고정돼 있어 로봇별 토픽으로 바꾼다
    return [GroupAction([SetRemap('/scan', 'scan'), bringup])]


def generate_launch_description():
    config = load_config()
    params_file = (config['navigation']['params_file']
                   or default_nav2_params(config['robot_model']))

    return LaunchDescription([
        DeclareLaunchArgument(
            'map', default_value='',
            description='지도 이름(maps.files) 또는 yaml 경로. 비우면 maps.default'),
        declare_use_sim_time(config),
        declare_rviz(config),
        DeclareLaunchArgument('params_file', default_value=params_file),

        OpaqueFunction(function=nav2, args=[config]),
        rviz_action(config, LaunchConfiguration('use_sim_time')),
    ])
