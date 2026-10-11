from functools import partial
from typing import Callable, List, Optional

import action_msgs.msg
import geographic_msgs.msg
import geometry_msgs.msg
import nav_msgs.msg
import rclpy
import rclpy.duration
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.parameter import Parameter
import tf2_geometry_msgs
import tf2_ros
from nav2_msgs.action import NavigateThroughPoses, NavigateToPose

from .config import MODE_THROUGH_POSES, MODE_TO_POSE
from .route_file import load_route, RouteError
from .route_geometry import (
    cut_after, cut_before, quaternion_to_yaw, route_length, trim_before,
    Waypoint, yaw_to_quaternion,
)

STATUS_UPDATE_PERIOD_SEC = 1.0


class RoutePublisher(Node):
    """Loads a route csv, publishes it and drives Nav2 along it. UI independent."""

    def __init__(self, cfg):
        super().__init__(
            'route_publisher',
            parameter_overrides=[Parameter('use_sim_time', value=cfg.use_sim_time)])
        self.cfg = cfg
        # Called from ROS or worker threads, so UI code must hand the text over in a thread-safe way.
        self.status_callback: Optional[Callable[[str], None]] = None

        self.geopoints: List[geographic_msgs.msg.GeoPoint] = []
        self.utms: List[geometry_msgs.msg.PoseStamped] = []
        self.route_path: Optional[str] = None
        self.poses: List[Waypoint] = []
        self.path: Optional[nav_msgs.msg.Path] = None
        self.odom: Optional[nav_msgs.msg.Odometry] = None
        self.is_route_valid = False
        self.navi_handle = None
        self.goals_in_flight = 0
        self.is_starting = False
        self.cancel_requested = False
        self.index = 0
        self.is_goal_accepted = False
        self.is_valid_distance_remaining = False
        self.mode_navi = MODE_THROUGH_POSES
        self.next_status_time = self.get_clock().now()

        self.tf_buffer = tf2_ros.Buffer()
        self.tf_listener = tf2_ros.TransformListener(self.tf_buffer, self)

        self.pub_route = self.create_publisher(nav_msgs.msg.Path, cfg.route_topic, 10)
        self.sub_odom = self.create_subscription(
            nav_msgs.msg.Odometry, cfg.odom_topic, self._odom_callback, 10)

        self.nav2_client_pose = ActionClient(self, NavigateToPose, cfg.to_pose_action)
        self.nav2_client_poses = ActionClient(
            self, NavigateThroughPoses, cfg.through_poses_action)

    def set_status(self, text):
        self.get_logger().info(text)
        callback = self.status_callback
        if callback is not None:
            callback(text)

    # ---- route file -------------------------------------------------------------------------

    def select_route(self, path):
        """Load a route csv. Returns True when the route is usable."""
        self.is_route_valid = False
        self.geopoints = []
        self.utms = []
        try:
            route = load_route(path)
        except RouteError as e:
            self.get_logger().error(str(e))
            self.set_status('Invalid route')
            return False

        for (lat, lon), point, zone in zip(route.latlons, route.points, route.utm_zones):
            geopoint = geographic_msgs.msg.GeoPoint()
            geopoint.latitude = lat
            geopoint.longitude = lon
            geopoint.altitude = 0.0
            self.geopoints.append(geopoint)
            self.utms.append(self._to_pose_stamped(Waypoint(*point), self.cfg.utm_frame))
            self.get_logger().debug(
                'Datum (latitude, longitude, altitude) is (%0.2f, %0.2f, %0.2f)' % (lat, lon, 0.0))
            self.get_logger().debug(
                'Datum UTM coordinate is (%02d, %0.2f, %0.2f)' % (zone, point.x, point.y))

        self.route_path = path
        self.is_route_valid = True
        self.get_logger().info(f'Route is {path}')
        return True

    # ---- conversions ------------------------------------------------------------------------

    def _to_pose_stamped(self, wp, frame_id):
        posestamp = geometry_msgs.msg.PoseStamped()
        posestamp.header.stamp = self.get_clock().now().to_msg()
        posestamp.header.frame_id = frame_id
        posestamp.pose.position.x = wp.x
        posestamp.pose.position.y = wp.y
        posestamp.pose.position.z = 0.0
        q = yaw_to_quaternion(wp.yaw)
        posestamp.pose.orientation.x = q[0]
        posestamp.pose.orientation.y = q[1]
        posestamp.pose.orientation.z = q[2]
        posestamp.pose.orientation.w = q[3]
        return posestamp

    @staticmethod
    def _to_waypoint(pose):
        o = pose.orientation
        return Waypoint(pose.position.x, pose.position.y,
                        quaternion_to_yaw(o.x, o.y, o.z, o.w))

    def _odom_xy(self):
        position = self.odom.pose.pose.position
        return position.x, position.y

    def _cut_before(self):
        return cut_before(self.poses, *self._odom_xy())

    def _cut_after(self):
        return cut_after(self.poses, self.cfg.max_route_distance)

    # ---- navigation -------------------------------------------------------------------------

    def start_navigation(self, mode):
        """Transform the route to the map frame and send it to Nav2. Returns True when sent.

        Blocks while waiting for the transform and the action server; NaviStop can be called
        meanwhile from another thread.
        """
        self.cancel_requested = False
        self.is_starting = True
        try:
            return self._start_navigation(mode)
        finally:
            self.is_starting = False

    def _start_navigation(self, mode):
        self.poses = []
        self.path = None

        if not self.is_route_valid:
            self.set_status('Invalid route')
            return False
        if self.odom is None:
            self.set_status('Odometry is not received')
            return False

        try:
            transform = self.tf_buffer.lookup_transform(
                self.cfg.map_frame, self.cfg.utm_frame, self.get_clock().now(),
                timeout=rclpy.duration.Duration(seconds=self.cfg.tf_timeout_sec))
        except tf2_ros.TransformException as e:
            self.get_logger().error(f'Failed to get transform {repr(e)}')
            self.set_status('Transform not available')
            return False

        if self.cancel_requested:
            self.set_status('Navigate canceled!')
            return False

        self.poses = [
            self._to_waypoint(tf2_geometry_msgs.do_transform_pose(utm.pose, transform))
            for utm in self.utms]
        self.poses = self._cut_before()
        self.poses = trim_before(self.poses, *self._odom_xy(), self.cfg.path_trim_radius)

        stamp = self.get_clock().now().to_msg()
        self.path = nav_msgs.msg.Path()
        self.path.header.stamp = stamp
        self.path.header.frame_id = self.cfg.pose_frame
        self.path.poses = [self._to_pose_stamped(wp, self.cfg.pose_frame) for wp in self.poses]
        for pose in self.path.poses:
            pose.header.stamp = stamp
        self.pub_route.publish(self.path)

        self.navi_handle = None
        self.mode_navi = mode
        self.is_goal_accepted = False
        self.is_valid_distance_remaining = False
        if self.mode_navi == MODE_TO_POSE:
            self.index = 0
            return self._send_goal_pose(self.path.poses[self.index])
        return self._send_goal_poses(self._cut_after())

    def stop_navigation(self):
        """Cancel the running goal. A goal that is still being sent is canceled when accepted."""
        handle = self.navi_handle
        if handle is None and self.goals_in_flight == 0 and not self.is_starting:
            self.set_status('Not navigating')
            return
        self.cancel_requested = True
        if handle is not None:
            handle.cancel_goal_async()
        self.set_status('Navigate canceling...')

    def _wait_for_server(self, client):
        self.get_logger().debug('Connecting for action server')
        while not client.wait_for_server(timeout_sec=1.0):
            if not rclpy.ok() or self.cancel_requested:
                return False
            self.set_status('Waiting for action server...')
        self.get_logger().debug('Connected for action server')
        return True

    def _send_goal_pose(self, posestamp):
        goal = NavigateToPose.Goal()
        goal.pose = posestamp
        if not self._wait_for_server(self.nav2_client_pose):
            return False
        self.goals_in_flight += 1
        future = self.nav2_client_pose.send_goal_async(
            goal, feedback_callback=self._feedback_callback)
        future.add_done_callback(self._response_callback)
        return True

    def _send_goal_poses(self, wps):
        goal = NavigateThroughPoses.Goal()
        goal.poses = [self._to_pose_stamped(wp, self.cfg.pose_frame) for wp in wps]
        if not self._wait_for_server(self.nav2_client_poses):
            return False
        self.goals_in_flight += 1
        future = self.nav2_client_poses.send_goal_async(
            goal, feedback_callback=self._feedback_callback)
        future.add_done_callback(self._response_callback)
        self.next_status_time = self.get_clock().now() + rclpy.duration.Duration(
            seconds=STATUS_UPDATE_PERIOD_SEC)
        return True

    def _feedback_callback(self, msg):
        if self.cancel_requested:
            return
        remaining = msg.feedback.distance_remaining
        if self.mode_navi == MODE_TO_POSE:
            reach = self.cfg.reach_range_to_pose
            if not self.is_valid_distance_remaining and remaining >= reach:
                self.is_valid_distance_remaining = True

            if (self.is_goal_accepted and self.is_valid_distance_remaining
                    and remaining < reach):
                if self.index + 1 < len(self.path.poses):
                    self.index += 1
                    self.is_goal_accepted = False
                    self.is_valid_distance_remaining = False
                    self._send_goal_pose(self.path.poses[self.index])
        else:
            reach = self.cfg.reach_range_through_poses
            if not self.is_valid_distance_remaining and remaining >= reach:
                self.is_valid_distance_remaining = True

            if (self.is_goal_accepted and self.is_valid_distance_remaining
                    and remaining < reach):
                self.is_goal_accepted = False
                self.is_valid_distance_remaining = False
                self.poses = self._cut_before()
                self._send_goal_poses(self._cut_after())

        if self.get_clock().now() > self.next_status_time:
            self.next_status_time = self.get_clock().now() + rclpy.duration.Duration(
                seconds=STATUS_UPDATE_PERIOD_SEC)
            length = route_length(self._cut_before())
            self.set_status(f'Distance remaining : {length:.02f} m')

    def _response_callback(self, future):
        self.goals_in_flight = max(0, self.goals_in_flight - 1)
        navi_handle = future.result()

        if not navi_handle.accepted:
            if self.mode_navi == MODE_TO_POSE:
                text = f'Navigate point rejected {self.index + 1}/{len(self.path.poses)}'
            else:
                text = f'Goal with {len(self.path.poses)} poses was rejected!'
            self.set_status(text)
            return

        self.navi_handle = navi_handle
        self.is_goal_accepted = True
        if self.cancel_requested:
            navi_handle.cancel_goal_async()
        else:
            if self.mode_navi == MODE_TO_POSE:
                text = f'Navigating point {self.index + 1}/{len(self.path.poses)}'
            else:
                text = f'Navigating with {len(self.path.poses)} goals....'
            self.set_status(text)

        navi_result = navi_handle.get_result_async()
        navi_result.add_done_callback(partial(self._result_callback, navi_handle))

    def _result_callback(self, handle, future):
        # A goal replaced by a newer one (preempted) must not touch the state of the new goal.
        if handle is not self.navi_handle:
            return
        status = future.result().status
        self.get_logger().debug(f'result status {status}, cancelled: {future.cancelled()}')

        goal_status = action_msgs.msg.GoalStatus
        if status == goal_status.STATUS_CANCELED or (
                self.cancel_requested and status != goal_status.STATUS_SUCCEEDED):
            self.navi_handle = None
            self.set_status('Navigate canceled!')
        elif status == goal_status.STATUS_SUCCEEDED:
            is_succeeded = False
            if self.mode_navi == MODE_TO_POSE:
                if self.index >= len(self.path.poses) - 1 or self.cancel_requested:
                    is_succeeded = True
                else:
                    self.is_goal_accepted = False
                    self.is_valid_distance_remaining = False
                    self._send_goal_pose(self.path.poses[self.index])
            else:
                self.is_goal_accepted = False
                self.is_valid_distance_remaining = False
                is_succeeded = True

            if is_succeeded:
                self.navi_handle = None
                self.set_status('Navigate succeeded!')
        elif status == goal_status.STATUS_ABORTED:
            self.navi_handle = None
            self.set_status('Navigate aborted!')

    def _odom_callback(self, msg):
        self.odom = msg

    def shutdown(self):
        self.nav2_client_pose.destroy()
        self.nav2_client_poses.destroy()
        self.destroy_node()
