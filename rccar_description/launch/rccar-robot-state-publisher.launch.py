#!/usr/bin/env python3

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import Command, FindExecutable, PathJoinSubstitution, LaunchConfiguration
from launch_ros.actions import Node
from launch.conditions import IfCondition, UnlessCondition


def generate_launch_description():

    # xacro_file = [ os.path.join( get_package_share_directory('rccar_description'), 'urdf', "rccar", "rccar.urdf.xacro" ) ]
    # xacro_file = [ os.path.join( get_package_share_directory('rccar_description'), 'urdf', "rccar-unimog", "rccar-unimog.urdf.xacro" ) ]
    xacro_file = [ os.path.join( get_package_share_directory('rccar_description'), 'urdf', "rccar-bronco", "rccar-bronco.urdf.xacro" ) ]

    use_sim_time = LaunchConfiguration('use_sim_time')
    xacro = LaunchConfiguration('xacro')

    declare_use_sim_time_cmd = DeclareLaunchArgument(
        'use_sim_time',
        default_value='false',
        description='Use simulation (Gazebo) clock if true'
    )

    declare_xacro_file_cmd = DeclareLaunchArgument(
        'xacro',
        default_value=xacro_file,
        description='Path for xacro file to load')

    robot_description_content = Command(
        [
            PathJoinSubstitution([FindExecutable(name="xacro")]),
            " ",
            xacro,
        ]
    )

    robot_state_publisher_node = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        output="both",
        parameters=[{
            "use_sim_time": use_sim_time,
            "robot_description": robot_description_content,
        }],
    )

    joint_state_publisher_node = Node(
        package="joint_state_publisher",
        executable="joint_state_publisher",
        output="both",
        condition=UnlessCondition(use_sim_time),
    )

    return LaunchDescription([
        declare_use_sim_time_cmd,
        declare_xacro_file_cmd,
        robot_state_publisher_node,
        joint_state_publisher_node,
    ])
