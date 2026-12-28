"""터틀봇 본체에서 실행한다: 모터 보드(OpenCR), 로봇 모델 TF, 라이다.

라이다는 config/robot.yaml 의 lidar.use 로 고른다. 기본 LDS 대신 다른 라이다를 쓰려고
TurtleBot3 의 robot.launch.py 를 쓰지 않고 같은 구성을 직접 띄운다.
"""
from delivery_bringup.config import (declare_use_sim_time, in_namespace, include_launch,
                                     lidar_actions, load_config, share)
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo, SetEnvironmentVariable
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    config = load_config()
    model = config['robot_model']
    use_sim_time = LaunchConfiguration('use_sim_time')

    robot = [
        # namespace 는 in_namespace 가 붙인다. 여기서 넘기면 TF 좌표계 이름에도 붙어 Nav2 와 어긋난다
        include_launch('turtlebot3_bringup', 'turtlebot3_state_publisher.launch.py',
                       {'use_sim_time': use_sim_time, 'namespace': ''}),
        Node(
            package='turtlebot3_node',
            executable='turtlebot3_ros',
            # turtlebot3_node 2.4 부터 namespace 파라미터가 필수다. 좌표계 이름에 접두어를 붙이지 않도록
            # 비워 둔다 (namespace 는 in_namespace 가 노드에 붙인다)
            parameters=[share('turtlebot3_bringup', 'param', model + '.yaml'),
                        {'namespace': ''}],
            arguments=['-i', LaunchConfiguration('usb_port')],
            output='screen'),
        *lidar_actions(config),
    ]

    warnings = []
    if config['use_sim_time']:
        warnings.append(LogInfo(msg=f'[delivery_bringup] 프로필이 "{config["profile"]}"입니다. '
                                    '실물 로봇은 DELIVERY_PROFILE=real 로 실행하세요.'))

    return LaunchDescription([
        SetEnvironmentVariable('TURTLEBOT3_MODEL', model),
        declare_use_sim_time(config),
        DeclareLaunchArgument('usb_port', default_value=config['base']['usb_port']),
        *warnings,
        *in_namespace(config, robot),
    ])
