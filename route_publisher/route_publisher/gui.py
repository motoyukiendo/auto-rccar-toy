import argparse
import signal
import sys
import threading

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFileDialog, QLabel, QLineEdit, QPushButton, QRadioButton, QWidget,
)

from .config import default_config_path, load_config, MODE_THROUGH_POSES, MODE_TO_POSE


class StatusBridge(QObject):
    """Moves status text from ROS/worker threads to the GUI thread."""

    text = Signal(str)


class MainWindow(QWidget):
    def __init__(self, node, route_dir):
        super().__init__()
        self._node = node
        self._route_dir = route_dir
        self._starting = False
        self.resize(320, 160)
        self.setWindowTitle('RoutePublisher')

        self.textbox = QLineEdit(self)
        self.textbox.setText('RouteFile.csv')
        self.textbox.resize(300, 20)
        self.textbox.move(10, 10)

        btn_file = QPushButton(self)
        btn_file.setText('FileSelect')
        btn_file.clicked.connect(self.select_route_file)
        btn_file.move(10, 40)

        btn_start = QPushButton(self)
        btn_start.setText('NaviStart')
        btn_start.clicked.connect(self.start_navigation)
        btn_start.move(10, 70)

        btn_stop = QPushButton(self)
        btn_stop.setText('NaviStop')
        btn_stop.clicked.connect(self.stop_navigation)
        btn_stop.move(10, 100)

        self.radio_navi_mode = QButtonGroup(self)

        rdo_to_pose = QRadioButton(self)
        rdo_to_pose.setText('TO POSE')
        rdo_to_pose.move(100, 70)
        self.radio_navi_mode.addButton(rdo_to_pose, MODE_TO_POSE)

        rdo_through_poses = QRadioButton(self)
        rdo_through_poses.setText('THROUGH POSES')
        rdo_through_poses.move(180, 70)
        self.radio_navi_mode.addButton(rdo_through_poses, MODE_THROUGH_POSES)

        rdo_through_poses.setChecked(True)

        self.lbl_status = QLabel(self)
        self.lbl_status.setText('')
        self.lbl_status.resize(300, 20)
        self.lbl_status.move(10, 130)
        self.lbl_status.setStyleSheet('border:1px solid gray')

        self._bridge = StatusBridge(self)
        self._bridge.text.connect(self.lbl_status.setText)
        node.status_callback = self._bridge.text.emit

    def select_route_file(self):
        file, _ = QFileDialog.getOpenFileName(
            None, 'Please select a file.', self._route_dir,
            'All Files (*);;Csv Files (*.csv)')
        if file:
            self.textbox.setText(file)
            self._node.select_route(file)

    def start_navigation(self):
        if self._starting:
            return
        self._starting = True
        mode = self.radio_navi_mode.checkedId()
        # The transform lookup and action server wait can take seconds; keep the GUI responsive.
        threading.Thread(target=self._start_worker, args=(mode,), daemon=True).start()

    def _start_worker(self, mode):
        try:
            self._node.start_navigation(mode)
        except Exception as e:
            self._bridge.text.emit(f'Error: {e}')
        finally:
            self._starting = False

    def stop_navigation(self):
        self._node.stop_navigation()


def parse_args(argv=None):
    p = argparse.ArgumentParser(description='Route publisher (GUI)')
    p.add_argument('--config', default=None, help='path to route_publisher.yaml')
    p.add_argument('--route-dir', default=None, help='route directory (overrides config)')
    return p.parse_known_args(argv)[0]


def main(argv=None):
    args = parse_args(argv)
    try:
        cfg = load_config(args.config or default_config_path(), route_dir=args.route_dir)
    except (OSError, ValueError, KeyError) as e:
        print(f'Error: {e}', file=sys.stderr)
        return 1

    from .ros_io import RosRunner
    runner = RosRunner(cfg)
    app = QApplication.instance() or QApplication(sys.argv)
    window = MainWindow(runner.node, cfg.route_dir)
    window.show()

    # Let Ctrl+C close the window; the timer wakes the interpreter so the handler runs.
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    wakeup = QTimer()
    wakeup.start(200)
    wakeup.timeout.connect(lambda: None)
    try:
        return app.exec()
    finally:
        runner.close()


if __name__ == '__main__':
    sys.exit(main())
