"""launch 파일들이 함께 쓰는 설정 읽기와 공용 launch 조각."""
import copy
import os

from ament_index_python.packages import get_package_share_directory
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node, PushRosNamespace, SetRemap
import yaml

PACKAGE = 'delivery_bringup'
REQUIRED_KEYS = ('profile', 'profiles', 'robot_model', 'namespace', 'rviz',
                 'base', 'lidar', 'maps', 'simulation', 'slam', 'navigation')


def config_path():
    """DELIVERY_CONFIG 가 있으면 그 파일, 없으면 패키지의 config/robot.yaml."""
    return os.environ.get('DELIVERY_CONFIG') or os.path.join(
        get_package_share_directory(PACKAGE), 'config', 'robot.yaml')


def _merge(base, override):
    """override 의 값으로 base 를 덮어쓴다. dict 는 안쪽까지 합친다."""
    merged = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def load_config(profile=None):
    """설정 파일을 읽고 프로필 값을 덮어쓴 결과를 돌려준다.

    프로필 우선순위: 인자 profile > 환경 변수 DELIVERY_PROFILE > 파일의 profile.
    """
    path = config_path()
    with open(path, encoding='utf-8') as f:
        config = yaml.safe_load(f) or {}
    missing = [key for key in REQUIRED_KEYS if key not in config]
    if missing:
        raise RuntimeError(f'{path}: 다음 항목이 없습니다: {", ".join(missing)}')

    name = profile or os.environ.get('DELIVERY_PROFILE') or config['profile']
    if name not in config['profiles']:
        raise RuntimeError(f'{path}: 프로필 "{name}"이 profiles 에 없습니다. '
                           f'가능한 값: {", ".join(config["profiles"])}')
    config = _merge(config, config['profiles'][name])
    config['profile'] = name
    return config


def to_launch_value(value):
    """YAML 값을 launch 인자 문자열로 바꾼다 (True -> 'true')."""
    return str(value).lower() if isinstance(value, bool) else str(value)


def share(package, *parts):
    return os.path.join(get_package_share_directory(package), *parts)


def include_launch(package, launch_file, arguments, condition=None):
    """다른 패키지의 launch/ 안에 있는 파일을 실행한다."""
    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(share(package, 'launch', launch_file)),
        launch_arguments=arguments.items(),
        condition=condition)


def include_from_config(section):
    """설정의 package / launch_file / arguments 로 launch 를 실행한다.

    arguments 의 각 값은 명령줄에서 '이름:=값' 으로 덮어쓸 수 있다.
    """
    arguments = section.get('arguments') or {}
    declared = [DeclareLaunchArgument(name, default_value=to_launch_value(value))
                for name, value in arguments.items()]
    return declared + [include_launch(
        section['package'], section['launch_file'],
        {name: LaunchConfiguration(name) for name in arguments})]


def selected_lidar(config):
    """lidar.use 로 고른 드라이버 설정."""
    lidar = config['lidar']
    if lidar['use'] not in lidar['drivers']:
        raise RuntimeError(f'lidar.use "{lidar["use"]}"이 lidar.drivers 에 없습니다. '
                           f'가능한 값: {", ".join(lidar["drivers"])}')
    return lidar['drivers'][lidar['use']]


def lidar_actions(config):
    """라이다 드라이버와, mount 가 있으면 base_link -> 라이다 TF."""
    driver = selected_lidar(config)
    actions = include_from_config(driver)
    mount = driver.get('mount')
    if mount:
        actions.append(Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='lidar_mount_tf',
            arguments=[
                '--x', str(mount.get('x', 0.0)), '--y', str(mount.get('y', 0.0)),
                '--z', str(mount.get('z', 0.0)), '--roll', str(mount.get('roll', 0.0)),
                '--pitch', str(mount.get('pitch', 0.0)), '--yaw', str(mount.get('yaw', 0.0)),
                '--frame-id', 'base_link', '--child-frame-id', driver['frame_id']]))
    return actions


def declare_use_sim_time(config):
    return DeclareLaunchArgument(
        'use_sim_time', default_value=to_launch_value(config['use_sim_time']),
        description='시뮬레이션 시계를 쓸지. 기본값은 프로필이 정한다')


def declare_rviz(config):
    return DeclareLaunchArgument(
        'rviz', default_value=to_launch_value(config['rviz']),
        description='RViz 를 띄울지 (화면 없는 터틀봇에서는 false)')


def in_namespace(config, actions):
    """namespace 가 설정돼 있으면 actions 를 그 안에서 실행한다.

    TF 도 /<namespace>/tf 로 보내 로봇끼리 섞이지 않게 한다 (Nav2 방식).
    라이다 토픽 /scan 도 /<namespace>/scan 으로 바꾼다.
    """
    namespace = config['namespace']
    if not namespace:
        return actions
    return [GroupAction([
        PushRosNamespace(namespace),
        SetRemap('/tf', 'tf'),
        SetRemap('/tf_static', 'tf_static'),
        SetRemap('/scan', 'scan'),
        *actions,
    ])]


def rviz_action(config, use_sim_time):
    """Nav2 의 RViz 를 띄운다 (delivery_navigation 에서 쓴다). namespace 가 있으면 그 로봇을 보는 설정을 쓴다."""
    namespace = config['namespace']
    view = 'nav2_namespaced_view.rviz' if namespace else 'nav2_default_view.rviz'
    return include_launch('nav2_bringup', 'rviz_launch.py', {
        'namespace': namespace,
        'use_namespace': to_launch_value(bool(namespace)),
        'rviz_config': share('nav2_bringup', 'rviz', view),
        'use_sim_time': use_sim_time,
    }, condition=IfCondition(LaunchConfiguration('rviz')))


def resolve_map(config, requested):
    """지도 이름이나 경로를 yaml 파일의 절대 경로로 바꾼다.

    비어 있으면 maps.default, maps.files 에 있는 이름이면 그 파일을 쓴다.
    상대 경로는 delivery_navigation 패키지의 maps/ 기준이다.
    """
    maps = config['maps']
    name = requested or maps.get('default') or ''
    files = maps.get('files') or {}
    if not name:
        raise RuntimeError('지도를 정하지 않았습니다. map:=<이름 또는 경로> 로 주거나 '
                           f'robot.yaml 의 maps.default 를 정하세요. 등록된 이름: {", ".join(files)}')
    path = os.path.expanduser(files.get(name, name))
    if not os.path.isabs(path):
        path = share('delivery_navigation', 'maps', path)
    if not os.path.isfile(path):
        raise RuntimeError(f'지도 파일이 없습니다: {path} (map:={name})')
    return path
