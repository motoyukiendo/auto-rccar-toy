import argparse
import os
import sys
import threading

from .config import (
    default_config_path, load_config, MODE_NAMES, MODE_THROUGH_POSES, MODE_TO_POSE, parse_mode,
)
from .route_file import list_route_files, resolve_route_path, RouteError

HELP = """Commands:
  f [number|name|path]  FileSelect: choose a route csv from the route directory
  m                     switch navigation mode (to_pose / through_poses)
  s                     NaviStart
  x                     NaviStop
  h                     show this help
  q                     quit"""


class CuiApp:
    """Interactive menu on top of a RoutePublisher-like node (select_route/start/stop)."""

    def __init__(self, node, route_dir, mode=MODE_THROUGH_POSES, out=print, input_fn=input):
        self.node = node
        self.route_dir = route_dir
        self.mode = mode
        self.out = out
        self.input_fn = input_fn
        self._start_thread = None
        node.status_callback = lambda text: self.out(f'[status] {text}')

    def select_file(self, arg=''):
        try:
            names = list_route_files(self.route_dir)
        except RouteError as e:
            self.out(str(e))
            return False
        if not arg:
            if not names:
                self.out(f'No csv files in {self.route_dir}')
                return False
            self.out(f'Route files in {self.route_dir}:')
            for i, name in enumerate(names, 1):
                self.out(f'  {i}: {name}')
            arg = self.input_fn('Number or file name (empty to cancel): ').strip()
            if not arg:
                return False
        if arg.isdigit():
            number = int(arg)
            if not 1 <= number <= len(names):
                self.out(f'Invalid number: {arg}')
                return False
            path = os.path.join(self.route_dir, names[number - 1])
        else:
            path = resolve_route_path(self.route_dir, arg)
        return self.node.select_route(path)

    def toggle_mode(self):
        self.mode = MODE_TO_POSE if self.mode == MODE_THROUGH_POSES else MODE_THROUGH_POSES
        self.out(f'Mode: {MODE_NAMES[self.mode]}')

    def start_navigation(self):
        # Starting waits for the transform and the action server; keep the prompt usable for NaviStop.
        if self._start_thread is not None and self._start_thread.is_alive():
            self.out('NaviStart is already in progress (x to stop)')
            return
        self._start_thread = threading.Thread(
            target=self._start_worker, args=(self.mode,), daemon=True)
        self._start_thread.start()

    def _start_worker(self, mode):
        try:
            self.node.start_navigation(mode)
        except Exception as e:
            self.out(f'Error: {e}')

    def join_start(self, timeout=None):
        if self._start_thread is not None:
            self._start_thread.join(timeout)

    def handle(self, line):
        """Run one command line. Returns False when the user quits."""
        parts = line.strip().split(maxsplit=1)
        if not parts:
            return True
        cmd = parts[0].lower()
        arg = parts[1] if len(parts) > 1 else ''
        if cmd in ('q', 'quit', 'exit'):
            return False
        if cmd in ('f', 'fileselect'):
            self.select_file(arg)
        elif cmd in ('m', 'mode'):
            self.toggle_mode()
        elif cmd in ('s', 'start', 'navistart'):
            self.start_navigation()
        elif cmd in ('x', 'stop', 'navistop'):
            self.node.stop_navigation()
        elif cmd in ('h', '?', 'help'):
            self.out(HELP)
        else:
            self.out(f'Unknown command: {cmd} (h for help)')
        return True

    def run(self):
        self.out(HELP)
        self.out(f'Mode: {MODE_NAMES[self.mode]}')
        while True:
            try:
                line = self.input_fn('route_publisher> ')
            except EOFError:
                return
            if not self.handle(line):
                return


def parse_args(argv=None):
    p = argparse.ArgumentParser(description='Route publisher (CUI)')
    p.add_argument('--config', default=None, help='path to route_publisher.yaml')
    p.add_argument('--route-dir', default=None, help='route directory (overrides config)')
    p.add_argument('--route', default=None, help='route csv (file name in route dir, or path)')
    p.add_argument('--mode', default='through_poses', help='to_pose or through_poses')
    return p.parse_known_args(argv)[0]


def main(argv=None):
    args = parse_args(argv)
    try:
        cfg = load_config(args.config or default_config_path(), route_dir=args.route_dir)
        mode = parse_mode(args.mode)
    except (OSError, ValueError, KeyError) as e:
        print(f'Error: {e}', file=sys.stderr)
        return 1

    from .ros_io import RosRunner
    runner = RosRunner(cfg)
    try:
        app = CuiApp(runner.node, cfg.route_dir, mode)
        if args.route:
            app.select_file(args.route)
        app.run()
        return 0
    except KeyboardInterrupt:
        print('\nInterrupted.', file=sys.stderr)
        return 130
    finally:
        runner.close()


if __name__ == '__main__':
    sys.exit(main())
