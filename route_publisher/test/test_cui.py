import os
import threading

from route_publisher.config import MODE_THROUGH_POSES, MODE_TO_POSE, PACKAGE_ROOT
from route_publisher.cui import CuiApp
from route_publisher.route_file import list_route_files

ROUTE_DIR = os.path.join(PACKAGE_ROOT, 'route')


class FakeNode:
    def __init__(self):
        self.status_callback = None
        self.selected = []
        self.started = []
        self.stopped = 0

    def select_route(self, path):
        self.selected.append(path)
        return True

    def start_navigation(self, mode):
        self.started.append(mode)

    def stop_navigation(self):
        self.stopped += 1


def _app(inputs=()):
    node = FakeNode()
    lines = []
    answers = iter(inputs)
    app = CuiApp(node, ROUTE_DIR, out=lines.append, input_fn=lambda _: next(answers))
    return app, node, lines


def test_file_select_by_number_and_name():
    app, node, _ = _app(['2'])
    app.handle('f')
    app.handle('f toki-route-003.csv')
    names = list_route_files(ROUTE_DIR)
    assert node.selected == [os.path.join(ROUTE_DIR, names[1]),
                             os.path.join(ROUTE_DIR, 'toki-route-003.csv')]


def test_file_select_invalid_number_and_cancel():
    app, node, lines = _app([''])
    app.handle('f 99')
    app.handle('f')
    assert node.selected == []
    assert any('Invalid number' in line for line in lines)


def test_start_stop_and_mode_toggle():
    app, node, _ = _app()
    app.handle('s')
    app.join_start()
    app.handle('m')
    app.handle('s')
    app.join_start()
    app.handle('x')
    assert node.started == [MODE_THROUGH_POSES, MODE_TO_POSE]
    assert node.stopped == 1


def test_quit_and_status_output():
    app, node, lines = _app()
    node.status_callback('hello')
    assert '[status] hello' in lines
    assert app.handle('') is True
    assert app.handle('q') is False


def test_stop_is_accepted_while_start_is_blocked():
    app, node, _ = _app()
    release = threading.Event()
    node.start_navigation = lambda mode: release.wait(5.0)
    app.handle('s')
    app.handle('x')
    assert node.stopped == 1
    release.set()
    app.join_start()
