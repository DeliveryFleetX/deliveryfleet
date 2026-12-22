"""slam_toolbox 로 지도를 만든다. /scan 과 odom -> base_footprint TF 가 필요하다."""
from delivery_bringup.config import (declare_rviz, declare_use_sim_time, in_namespace,
                                     include_launch, load_config, rviz_action, share)
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    config = load_config()
    use_sim_time = LaunchConfiguration('use_sim_time')
    params_file = config['slam']['params_file'] or share(
        'slam_toolbox', 'config', 'mapper_params_online_async.yaml')

    return LaunchDescription([
        declare_use_sim_time(config),
        declare_rviz(config),
        DeclareLaunchArgument('params_file', default_value=params_file),

        *in_namespace(config, [
            include_launch('slam_toolbox', 'online_async_launch.py', {
                'use_sim_time': use_sim_time,
                'slam_params_file': LaunchConfiguration('params_file'),
            }),
        ]),
        rviz_action(config, use_sim_time),
    ])
