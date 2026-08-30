#!/usr/bin/env python3

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import OpaqueFunction
from launch.actions import DeclareLaunchArgument
from launch.actions import AppendEnvironmentVariable
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution, PythonExpression
from launch_ros.actions import Node


def launch_setup(context):
    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')
    pkg_gazebo_launch = get_package_share_directory('rccar_gazebo')
    pkg_robot_description = get_package_share_directory('rccar_description')

    use_sim_time = LaunchConfiguration('use_sim_time')
    world = LaunchConfiguration('world').perform(context)
    model = LaunchConfiguration('model').perform(context)

    world_file = PathJoinSubstitution( [pkg_gazebo_launch, 'worlds', world] )
    sdf_file_path = PathJoinSubstitution( [pkg_robot_description, "models", model, f"{model}.sdf"] )
    xacro_file_path = PathJoinSubstitution( [pkg_robot_description, "urdf", model, f"{model}.urdf.xacro"] )

    gz_resource_path = os.path.join(pkg_gazebo_launch, 'models')
    gz_resource_path = gz_resource_path + ':' + os.path.join(pkg_robot_description, 'models')
    gz_plugins_path = os.path.join(pkg_gazebo_launch, 'plugins')
    rgl_patterns_dir = os.path.join(pkg_gazebo_launch, 'plugins', 'RGLGazeboPlugin', 'lidar_patterns')
    param_file = os.path.join( pkg_gazebo_launch, 'config', 'rccar_gazebo_param.yaml' )

    set_env_gz_resource = AppendEnvironmentVariable( 'GZ_SIM_RESOURCE_PATH', gz_resource_path )
    set_env_gz_plugin = AppendEnvironmentVariable( 'GZ_SIM_PLUGIN_PATH', gz_plugins_path )
    set_env_rgl_patterns = AppendEnvironmentVariable( 'RGL_PATTERNS_DIR', rgl_patterns_dir )

    gzserver_cmd = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py')
        ),
        # launch_arguments={'gz_args': ['-r -s -v2 ', world_file], 'on_exit_shutdown': 'true'}.items()
        launch_arguments={'gz_args': ['-r -s -v4 ', world_file], 'on_exit_shutdown': 'true'}.items()
    )

    gzclient_cmd = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={'gz_args': '-g -v2 ', 'on_exit_shutdown': 'true'}.items()
    )

    robot_state_publisher_cmd = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_robot_description, 'launch', 'rccar-robot-state-publisher.launch.py')),
        launch_arguments={'use_sim_time': use_sim_time, 'xacro': xacro_file_path}.items()
    )

    start_gazebo_ros_spawner_cmd = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=[
            '-name', model,
            # '-topic', 'robot_description',
            '-file', sdf_file_path,
            # empty
            '-x', '0.0',
            '-y', '0.0',
            '-z', '0.15',
            '-Y', '0.0',
            # sonoma
            # '-x', '278.08',
            # '-y', '-134.22',
            # '-z', '2.86',
            # '-Y', '0.97',
            # simple_baylands
            # '-x', '-10',
            # '-y', '305.0',
            # '-z', '0.1',
            # '-Y', '0.0',
        ],
        output='screen',
    )

    start_gazebo_ros_bridge_cmd = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '--ros-args',
            '-p',
            f'config_file:={param_file}',
        ],
        output='screen',
    )

    launch_actions = []

    launch_actions.append(set_env_gz_resource)
    launch_actions.append(set_env_gz_plugin)
    launch_actions.append(set_env_rgl_patterns)
    launch_actions.append(gzserver_cmd)
    launch_actions.append(gzclient_cmd)
    launch_actions.append(robot_state_publisher_cmd)
    launch_actions.append(start_gazebo_ros_spawner_cmd)
    launch_actions.append(start_gazebo_ros_bridge_cmd)

    return launch_actions


def generate_launch_description():

    declare_use_sim_time_cmd = DeclareLaunchArgument(
        'use_sim_time',
        default_value='true',
        description='Use simulation (Gazebo) clock if true'
    )

    declare_world_file_cmd = DeclareLaunchArgument(
        'world',
        default_value='empty.world',
        description='File name for world file to load')

    declare_model_file_cmd = DeclareLaunchArgument(
        'model',
        default_value='rccar',
        description='Base model name of the xacro and sdf files to load')

    deferred_launch_action = OpaqueFunction(function=launch_setup)

    ld = LaunchDescription()

    ld.add_action(declare_use_sim_time_cmd)
    ld.add_action(declare_world_file_cmd)
    ld.add_action(declare_model_file_cmd)
    ld.add_action(deferred_launch_action)

    return ld
