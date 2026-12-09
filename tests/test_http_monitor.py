import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from cloud.http_monitor import HttpMonitor
from cloud.controller import Controller


class HealthHandler(BaseHTTPRequestHandler):
    status = 503
    def do_GET(self):
        self.send_response(self.status)
        self.end_headers()
    def log_message(self, *args):
        pass


class MonitorTests(unittest.TestCase):
    def test_deduplication_and_verified_recovery(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), HealthHandler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        controller = Controller()
        monitor = HttpMonitor(controller, [{'name': 'service', 'url': f'http://127.0.0.1:{server.server_port}'}])
        try:
            HealthHandler.status = 503
            monitor.check_once()
            monitor.check_once()
            self.assertEqual(len(controller.open_incidents()), 1)
            HealthHandler.status = 200
            monitor.check_once()
            self.assertEqual(len(controller.open_incidents()), 0)
            HealthHandler.status = 503
            monitor.check_once()
            self.assertEqual(len(controller.incidents), 2)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    unittest.main()
