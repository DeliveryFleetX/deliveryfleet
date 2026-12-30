"""터틀봇(라즈베리파이)에서 실행한다: 본체와 라이다, 그리고 mode 에 따라 SLAM 또는 Nav2.

  mode:=base  본체와 라이다만 (SLAM 이나 Nav2 를 다른 PC 에서 돌릴 때)
  mode:=slam  + SLAM (cartographer). 지도 만들기용, Nav2 없음
  mode:=nav   + Nav2 (AMCL 포함). 저장된 지도로 자율주행. map:=<이름 또는 경로>

터틀봇에는 화면이 없어 RViz 는 띄우지 않는다. 화면 확인은 조종 PC 에서 한다.
보통은 이 파일 대신 turtlebot/bringup.sh 로 실행한다 (설치, 빌드 확인까지 한다).
"""
from delivery_bringup.config import declare_use_sim_time, include_launch, load_config
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration

# mode 이름: 본체와 함께 띄울 delivery_navigation 의 launch 파일
MODES = {
    'base': None,
    'slam': 'slam.launch.py',
    'nav': 'navigation.launch.py',
}


def robot_stack(context):
    mode = LaunchConfiguration('mode').perform(context)
    if mode not in MODES:
        raise RuntimeError(f'mode "{mode}"은 없는 값입니다. 가능한 값: {", ".join(MODES)}')

    use_sim_time = LaunchConfiguration('use_sim_time')
    actions = [include_launch('delivery_bringup', 'robot.launch.py',
                              {'use_sim_time': use_sim_time})]
    launch_file = MODES[mode]
    if launch_file:
        arguments = {'use_sim_time': use_sim_time, 'rviz': 'false'}
        if mode == 'nav':
            arguments['map'] = LaunchConfiguration('map')
        actions.append(include_launch('delivery_navigation', launch_file, arguments))
    return actions


def generate_launch_description():
    config = load_config()

    return LaunchDescription([
        DeclareLaunchArgument(
            'mode', default_value='base',
            description='base: 본체+라이다, slam: +SLAM (Nav2 없음), nav: +Nav2'),
        DeclareLaunchArgument(
            'map', default_value='',
            description='mode:=nav 에서 쓸 지도 이름(maps.files) 또는 yaml 경로. 비우면 maps.default'),
        declare_use_sim_time(config),
        OpaqueFunction(function=robot_stack),
    ])
