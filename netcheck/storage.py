"""Small, local JSON history and plain-text incident reports."""
import json
import os
from pathlib import Path
from .core import advice

HISTORY_PATH = Path.home() / '.netcheck' / 'history.json'


def load_history(path=HISTORY_PATH):
    path = Path(path)
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, list) or not all(isinstance(item, dict) and {'target', 'timestamp', 'checks', 'demo'} <= item.keys() for item in data):
        raise ValueError('Invalid history file.')
    return data


def save_history(reports, path=HISTORY_PATH):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(reports[:100], indent=2), encoding='utf-8')
    os.replace(temporary, path)


def format_report(report):
    target = report['target']
    lines = ['NETCHECK | NETWORK DIAGNOSTICS', 'Portfolio project: Amir Dewan',
             f"Target: {target['host']}:{target['port']} ({target['protocol'].upper()})",
             f"UTC: {report['timestamp']}", f"Mode: {'SIMULATED DEMO' if report['demo'] else 'LIVE'}", '']
    for check in report['checks']:
        lines.append(f"{check['name']:<5} {check['status']:<5} {check['duration_ms']:>7.1f} ms | {check['detail']}")
    return '\n'.join(lines + ['', 'Suggested next step:', advice(report), ''])
