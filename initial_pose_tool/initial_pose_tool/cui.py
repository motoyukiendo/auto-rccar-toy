import argparse
import sys

from .config import default_config_path, load_config, with_overrides
from .ros_io import RosIO
from .session import CancelledError, SessionError, run_measurement
from .writer import save_results


def parse_args(argv=None):
    p = argparse.ArgumentParser(description='Initial pose tool (CUI)')
    p.add_argument('--config', default=None, help='path to initial_pose_tool.yaml')
    p.add_argument('--distance', type=float, default=None, help='straight distance [m] (overrides config)')
    p.add_argument('--speed', type=float, default=None, help='forward speed [m/s] (overrides config)')
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    cfg = load_config(args.config or default_config_path())
    cfg = with_overrides(cfg, distance_m=args.distance, forward_speed=args.speed)

    io = RosIO(cfg)
    try:
        print(f'Distance {cfg.distance_m} m, speed {cfg.forward_speed} m/s, '
              f'RTK fixed required: {cfg.require_rtk_fixed}')
        print('Place the car where you want to start. Press Enter to start (Ctrl+C to quit).')
        input()
        result = run_measurement(cfg, io, log=print)
        yaml_path, txt_path = save_results(cfg, result)
        print(f'Yaw: {result.yaw_deg:.3f} deg ({result.yaw_rad:.6f} rad)')
        print(f'Stop position from map origin: x={result.x:.4f} m, y={result.y:.4f} m')
        print(f'YAML: {yaml_path}')
        print(f'TXT:  {txt_path}')
        return 0
    except CancelledError as e:
        print(f'Cancelled: {e}')
        return 1
    except SessionError as e:
        print(f'Error: {e}', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        io.cancel()
        print('\nInterrupted.', file=sys.stderr)
        return 130
    finally:
        io.close()


if __name__ == '__main__':
    sys.exit(main())
