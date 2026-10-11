import math
import threading
import time

import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import NavSatFix

from .session import Fix


class RosIO:
    """ROS 2 implementation of the MotionIO protocol used by run_measurement."""

    def __init__(self, cfg):
        if not rclpy.ok():
            rclpy.init()
        self._node = Node('initial_pose_tool')
        self._lock = threading.Lock()
        self._latest = None
        self._cancel = threading.Event()

        qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.BEST_EFFORT)
        self._node.create_subscription(NavSatFix, cfg.gnss_topic, self._on_fix, qos)
        self._cmd_pub = self._node.create_publisher(Twist, cfg.cmd_vel_topic, 10)

        self._executor = SingleThreadedExecutor()
        self._executor.add_node(self._node)
        self._spin_thread = threading.Thread(target=self._spin, daemon=True)
        self._spin_thread.start()

    def _spin(self):
        try:
            self._executor.spin()
        except ExternalShutdownException:
            pass

    def _on_fix(self, msg):
        if math.isnan(msg.latitude) or math.isnan(msg.longitude):
            return
        fix = Fix(msg.latitude, msg.longitude, msg.status.status, time.monotonic())
        with self._lock:
            self._latest = fix

    def latest_fix(self):
        with self._lock:
            return self._latest

    def publish_linear_x(self, v):
        msg = Twist()
        msg.linear.x = float(v)
        self._cmd_pub.publish(msg)

    def now(self):
        return time.monotonic()

    def sleep(self, sec):
        self._cancel.wait(max(0.0, sec))

    def cancelled(self):
        return self._cancel.is_set()

    def cancel(self):
        self._cancel.set()

    def reset_cancel(self):
        self._cancel.clear()

    def close(self):
        try:
            self.publish_linear_x(0.0)
        except Exception:
            pass
        self._executor.shutdown()
        self._spin_thread.join(timeout=2.0)
        self._node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
