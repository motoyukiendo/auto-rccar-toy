import argparse
import sys
import time

from PySide6.QtCore import QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from .config import default_config_path, load_config, with_overrides
from .ros_io import RosIO
from .session import CancelledError, run_measurement
from .writer import save_results


class MeasureWorker(QThread):
    log = Signal(str)
    succeeded = Signal(object, str, str)
    failed = Signal(str)

    def __init__(self, cfg, io):
        super().__init__()
        self._cfg = cfg
        self._io = io

    def run(self):
        try:
            result = run_measurement(self._cfg, self._io, log=self.log.emit)
            yaml_path, txt_path = save_results(self._cfg, result)
            self.succeeded.emit(result, yaml_path, txt_path)
        except CancelledError as e:
            self.failed.emit(f'Cancelled: {e}')
        except Exception as e:
            self.failed.emit(str(e))


class MainWindow(QMainWindow):
    def __init__(self, cfg, io):
        super().__init__()
        self._cfg = cfg
        self._io = io
        self._worker = None
        self.setWindowTitle('Initial Pose Tool')

        central = QWidget()
        root = QVBoxLayout(central)

        settings = QGroupBox('Settings')
        form = QFormLayout(settings)
        self._distance = QDoubleSpinBox()
        self._distance.setRange(0.05, 10.0)
        self._distance.setDecimals(3)
        self._distance.setSingleStep(0.05)
        self._distance.setSuffix(' m')
        self._distance.setValue(cfg.distance_m)
        self._speed = QDoubleSpinBox()
        self._speed.setRange(0.01, 1.0)
        self._speed.setDecimals(2)
        self._speed.setSingleStep(0.01)
        self._speed.setSuffix(' m/s')
        self._speed.setValue(cfg.forward_speed)
        form.addRow('Straight distance:', self._distance)
        form.addRow('Forward speed:', self._speed)
        form.addRow('Require RTK fixed:', QLabel(str(cfg.require_rtk_fixed)))
        form.addRow('Stop settle time:', QLabel(f'{cfg.stop_settle_sec} s'))
        form.addRow('YAML output:', QLabel(f'{cfg.yaml_path}' if cfg.overwrite_config
                                           else f'{cfg.output_dir}/<stem>_<timestamp>.yaml'))
        form.addRow('TXT output:', QLabel(cfg.txt_path))
        root.addWidget(settings)

        status_box = QGroupBox('GNSS status')
        status_layout = QVBoxLayout(status_box)
        self._fix_label = QLabel('GNSS: waiting for data...')
        status_layout.addWidget(self._fix_label)
        root.addWidget(status_box)

        buttons = QHBoxLayout()
        self._start_btn = QPushButton('Start')
        self._stop_btn = QPushButton('Stop')
        self._stop_btn.setEnabled(False)
        buttons.addWidget(self._start_btn)
        buttons.addWidget(self._stop_btn)
        root.addLayout(buttons)

        self._result_label = QLabel('Result: not measured yet')
        root.addWidget(self._result_label)

        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)
        root.addWidget(self._log)

        self.setCentralWidget(central)
        self.resize(640, 640)

        self._start_btn.clicked.connect(self._on_start)
        self._stop_btn.clicked.connect(self._on_stop)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_fix_status)
        self._timer.start(500)

    def _update_fix_status(self):
        fix = self._io.latest_fix()
        if fix is None:
            self._fix_label.setText('GNSS: no data received')
            return
        age = self._io.now() - fix.stamp
        if fix.status == self._cfg.rtk_fixed_status:
            state = 'RTK FIXED'
        else:
            state = f'NOT RTK FIXED (status {fix.status})'
        self._fix_label.setText(
            f'GNSS: lat {fix.lat:.8f}, lon {fix.lon:.8f}, {state}, age {age:.1f} s')

    def _append_log(self, text):
        self._log.appendPlainText(f'[{time.strftime("%H:%M:%S")}] {text}')

    def _on_start(self):
        try:
            cfg = with_overrides(self._cfg, distance_m=self._distance.value(),
                                 forward_speed=self._speed.value())
        except ValueError as e:
            QMessageBox.warning(self, 'Invalid settings', str(e))
            return
        self._io.reset_cancel()
        self._worker = MeasureWorker(cfg, self._io)
        self._worker.log.connect(self._append_log)
        self._worker.succeeded.connect(self._on_succeeded)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished.connect(self._on_worker_done)
        self._set_running(True)
        self._append_log('Started. Drive straight, then wait for the result.')
        self._worker.start()

    def _on_stop(self):
        self._append_log('Stop requested. Sending zero velocity.')
        self._io.cancel()

    def _on_succeeded(self, result, yaml_path, txt_path):
        self._result_label.setText(
            f'Result: yaw {result.yaw_deg:.3f} deg ({result.yaw_rad:.6f} rad), '
            f'x {result.x:.4f} m, y {result.y:.4f} m')
        self._append_log(f'YAML saved: {yaml_path}')
        self._append_log(f'TXT saved: {txt_path}')

    def _on_failed(self, message):
        self._result_label.setText('Result: failed')
        self._append_log(f'Error: {message}')

    def _on_worker_done(self):
        self._set_running(False)

    def _set_running(self, running):
        self._start_btn.setEnabled(not running)
        self._stop_btn.setEnabled(running)
        self._distance.setEnabled(not running)
        self._speed.setEnabled(not running)

    def closeEvent(self, event):
        if self._worker is not None and self._worker.isRunning():
            self._io.cancel()
            self._worker.wait(5000)
        super().closeEvent(event)


def parse_args(argv=None):
    p = argparse.ArgumentParser(description='Initial pose tool (GUI)')
    p.add_argument('--config', default=None, help='path to initial_pose_tool.yaml')
    return p.parse_known_args(argv)[0]


def main(argv=None):
    args = parse_args(argv)
    cfg = load_config(args.config or default_config_path())
    io = RosIO(cfg)
    app = QApplication.instance() or QApplication(sys.argv)
    window = MainWindow(cfg, io)
    window.show()
    try:
        return app.exec()
    finally:
        io.close()


if __name__ == '__main__':
    sys.exit(main())
