"""Run the desktop application or use a terminal for quick checks."""
import argparse
import json
from .core import diagnose, validate_target, demo_report
from .storage import format_report


def main():
    parser = argparse.ArgumentParser(description='NetCheck — single-target network diagnostics')
    parser.add_argument('host', nargs='?', help='Hostname or IP address; omit for desktop UI')
    parser.add_argument('--port', type=int)
    parser.add_argument('--protocol', choices=['https', 'http', 'tcp'], default='https')
    parser.add_argument('--timeout', type=float, default=4)
    parser.add_argument('--json', action='store_true', help='Output JSON instead of a text report')
    parser.add_argument('--demo', action='store_true', help='Print simulated results without network access')
    args = parser.parse_args()
    if not args.host and not args.demo:
        from .ui import launch
        launch()
        return 0
    try:
        port = args.port if args.port is not None else (443 if args.protocol == 'https' else 80)
        report = demo_report() if args.demo else diagnose(validate_target(args.host, port, args.protocol), args.timeout)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2) if args.json else format_report(report))
    return 1 if any(c['status'] == 'FAIL' for c in report['checks']) else 0


if __name__ == '__main__':
    raise SystemExit(main())
