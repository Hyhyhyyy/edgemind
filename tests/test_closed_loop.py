"""Real local HTTP traffic; only the upstream model is a deterministic fixture."""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from cloud.controller import Controller
from cloud.http_monitor import HttpMonitor
from cloud.vllm_gateway import VLLMGateway
from agent.diagnoser import Diagnoser


class Fixture(BaseHTTPRequestHandler):
    health = 503
    requests_seen = 0
    def do_GET(self):
        self.send_response(self.health)
        self.end_headers()
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        assert body['messages']
        type(self).requests_seen += 1
        decision = {'root_cause': 'fixture unavailable', 'severity': 'warning', 'actions': ['alert_oncall']}
        payload = json.dumps({'choices': [{'message': {'content': json.dumps(decision)}}]}).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
    def log_message(self, *args):
        pass


def test_fault_diagnosis_restart_recovery(tmp_path):
    Fixture.health, Fixture.requests_seen = 503, 0
    server = ThreadingHTTPServer(('127.0.0.1', 0), Fixture)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    endpoint = f'http://127.0.0.1:{server.server_port}'
    targets = [{'name': 'local-service', 'url': endpoint + '/health'}]
    database = tmp_path / 'state.sqlite3'
    try:
        gateway = VLLMGateway(endpoint, 'fixture-model')
        controller = Controller(state_path=database)
        monitor = HttpMonitor(controller, targets)
        monitor.check_once()
        agent = Diagnoser(controller, gateway)
        agent.dry_run = True
        summaries = agent.diagnose_once()
        assert summaries[0]['source'] == 'llm'  # HTTP transport, not built-in mock.
        assert summaries[0]['actions'] == []
        assert Fixture.requests_seen == 1
        assert len(controller.open_incidents()) == 1
        restored = Controller(state_path=database)
        monitor = HttpMonitor(restored, targets)
        monitor.check_once()
        resumed = Diagnoser(restored, gateway)
        resumed.dry_run = True
        assert resumed.diagnose_once() == []
        assert len(restored.incidents) == 1
        Fixture.health = 200
        monitor.check_once()
        final = Controller(state_path=database)
        assert final.open_incidents() == []
        assert final.incidents[0].context['diagnosis']['root_cause'] == 'fixture unavailable'
        assert final.incidents[0].context['resolution'] == 'HTTP probe recovered'
    finally:
        server.shutdown()
        server.server_close()
