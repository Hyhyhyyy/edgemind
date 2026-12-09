import json
import os
import sys
import unittest
import urllib.request
from urllib.error import HTTPError
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from cloud.api import start_api
from cloud.controller import Controller
from cloud.vllm_gateway import VLLMGateway
from common.config import CONFIG


class HttpAPI(unittest.TestCase):
    def setUp(self):
        self.config = patch.multiple(CONFIG, cloud_http_host='127.0.0.1', cloud_http_port=0)
        self.config.start()
        self.gateway = VLLMGateway()
        self.server = start_api(Controller(), None, self.gateway)
        self.url = 'http://127.0.0.1:' + str(self.server.server_port)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.config.stop()

    def post(self, body):
        request = urllib.request.Request(self.url + '/v1/chat/completions', data=body,
                                         headers={'Content-Type': 'application/json'})
        return urllib.request.urlopen(request, timeout=5)

    def test_status_and_chat(self):
        with urllib.request.urlopen(self.url + '/api/status', timeout=5) as response:
            self.assertEqual(json.load(response)['vllm_mode'], 'mock')
        with self.post(b'{"messages":[{"role":"user","content":"hello"}]}') as response:
            self.assertIn('choices', json.load(response))

    def test_bad_payloads(self):
        for body in (b'{', b'[]', b'{}', b'{"messages":[1]}'):
            with self.subTest(body=body), self.assertRaises(HTTPError) as error:
                self.post(body)
            self.assertEqual(error.exception.code, 400)

    def test_upstream_failure(self):
        with patch.object(self.gateway, 'chat', side_effect=RuntimeError('private upstream detail')):
            with self.assertRaises(HTTPError) as error:
                self.post(b'{"messages":[{"role":"user","content":"hello"}]}')
            self.assertEqual(error.exception.code, 502)
            self.assertNotIn(b'private', error.exception.read())


if __name__ == '__main__':
    unittest.main()
