import threading

import rclpy
from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor

from .route_publisher import RoutePublisher


class RosRunner:
    """Owns rclpy, the RoutePublisher node and the thread that spins it."""

    def __init__(self, cfg, args=None):
        if not rclpy.ok():
            rclpy.init(args=args)
        self.node = RoutePublisher(cfg)
        self._closing = threading.Event()
        self._executor = SingleThreadedExecutor()
        self._executor.add_node(self.node)
        self._spin_thread = threading.Thread(target=self._spin, daemon=True)
        self._spin_thread.start()

    def _spin(self):
        # An exception in one callback must not stop the executor, otherwise goal responses
        # (and so NaviStop) would never be processed again.
        while rclpy.ok() and not self._closing.is_set():
            try:
                self._executor.spin_once(timeout_sec=0.1)
            except ExternalShutdownException:
                return
            except Exception as e:
                self.node.get_logger().error(f'Callback error: {e!r}')

    def close(self):
        self._closing.set()
        self._spin_thread.join(timeout=2.0)
        self._executor.shutdown()
        self.node.shutdown()
        if rclpy.ok():
            rclpy.shutdown()
