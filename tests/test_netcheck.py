import json
from pathlib import Path
import socket
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from netcheck.core import validate_target, diagnose, advice, demo_report
from netcheck.storage import load_history, save_history, format_report


class Handler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, *_):
        pass


class DiagnosticsTests(unittest.TestCase):
    def test_hostname_normalisation(self):
        self.assertEqual(validate_target(' Example.COM. ', '443', 'https').host, 'example.com')

    def test_ipv6(self):
        self.assertEqual(validate_target('::1', 80, 'tcp').host, '::1')

    def test_reject_invalid_input(self):
        for host, port, proto in [('https://example.com', 443, 'https'), ('10.0.0.0/8', 80, 'tcp'), ('*.example.com', 80, 'http'), ('example.com', 0, 'tcp'), ('example.com', 65536, 'tcp'), ('example.com', 80, 'ftp')]:
            with self.subTest(host=host, port=port, proto=proto), self.assertRaises(ValueError):
                validate_target(host, port, proto)

    def test_dns_failure_skips_followup(self):
        with patch('netcheck.core.dns_check', side_effect=socket.gaierror('unresolved')):
            report = diagnose(validate_target('example.com', 443, 'https'))
        self.assertEqual([c['status'] for c in report['checks']], ['FAIL', 'SKIP', 'SKIP', 'SKIP'])
        self.assertIn('DNS', advice(report))

    def test_tcp_failure(self):
        with patch('netcheck.core.dns_check', return_value=('PASS', '127.0.0.1')), patch('netcheck.core.tcp_check', side_effect=ConnectionRefusedError('closed')):
            report = diagnose(validate_target('localhost', 443, 'https'))
        self.assertEqual([c['status'] for c in report['checks']], ['PASS', 'FAIL', 'SKIP', 'SKIP'])

    def test_tls_failure_skips_http(self):
        with patch('netcheck.core.dns_check', return_value=('PASS', '127.0.0.1')), patch('netcheck.core.tcp_check', return_value=('PASS', 'connected')), patch('netcheck.core.tls_check', side_effect=OSError('bad certificate')):
            report = diagnose(validate_target('localhost', 443, 'https'))
        self.assertEqual([c['status'] for c in report['checks']], ['PASS', 'PASS', 'FAIL', 'SKIP'])

    def test_loopback_http(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            report = diagnose(validate_target('127.0.0.1', server.server_port, 'http'))
            self.assertEqual([c['status'] for c in report['checks']], ['PASS', 'PASS', 'PASS'])
            self.assertIn('HTTP 200', report['checks'][-1]['detail'])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_demo_label_and_advice(self):
        report = demo_report()
        self.assertTrue(report['demo'])
        self.assertIn('SIMULATED DEMO', format_report(report))
        self.assertIn('renewal', advice(report))

    def test_history_round_trip_and_cap(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'history.json'
            self.assertEqual(load_history(path), [])
            report = demo_report()
            save_history([report] * 101, path)
            self.assertEqual(load_history(path), [report] * 100)

    def test_history_rejects_invalid_data(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'history.json'
            path.write_text(json.dumps({'bad': True}))
            with self.assertRaises(ValueError):
                load_history(path)


if __name__ == '__main__':
    unittest.main()
