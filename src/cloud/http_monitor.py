"""Read-only HTTP health checks for explicitly configured local/user services."""
import threading
import time
import urllib.request
from urllib.error import HTTPError
import os
from common.protocol import Incident


class HttpMonitor:
    def __init__(self, controller, targets, interval=30, timeout=5):
        self.controller = controller
        self.targets = targets
        self.interval = interval
        self.timeout = timeout
        self.stop_event = threading.Event()
        self.thread = None
        self.active = {i.node_id: i for i in controller.open_incidents() if i.kind == 'http_unhealthy'}

    def check_once(self):
        for target in self.targets:
            headers = {}
            if target.get('token_env'):
                token = os.getenv(target['token_env'], '')
                if token:
                    headers['Authorization'] = 'Bearer ' + token
            request = urllib.request.Request(target['url'], headers=headers, method='GET')
            try:
                # Do not follow redirects: a health probe must not forward credentials elsewhere.
                opener = urllib.request.build_opener(NoRedirect())
                with opener.open(request, timeout=self.timeout) as response:
                    status = response.status
                healthy = status in target.get('expected_status', [200])
            except HTTPError as exc:
                status = exc.code
                healthy = status in target.get('expected_status', [200])
                exc.close()
            except (OSError, ValueError):
                status, healthy = None, False
            name = target['name']
            with self.controller._lock:
                if healthy:
                    previous = self.active.pop(name, None)
                    if previous:
                        self.controller.resolve_incident(previous, 'HTTP probe recovered')
                elif name not in self.active:
                    incident = Incident(node_id=name, kind='http_unhealthy', severity='warning',
                                        message=f'Health check failed; HTTP status={status}',
                                        context={'probe_status': status})
                    self.controller.incidents.append(incident)
                    self.active[name] = incident
            self.controller.save_state()

    def start(self):
        def loop():
            while not self.stop_event.is_set():
                self.check_once()
                self.stop_event.wait(self.interval)
        self.thread = threading.Thread(target=loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=self.timeout + 1)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None
