import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from cloud.vllm_gateway import VLLMGateway, ChatMessage
from cloud.controller import Controller
from agent.diagnoser import Diagnoser
from common.protocol import Incident


class GatewayFailures(unittest.TestCase):
    def test_remote_failure_is_not_mock_success(self):
        gateway = VLLMGateway('https://example.invalid/v1', 'test')
        with patch('urllib.request.urlopen', side_effect=OSError('offline')) as call:
            with self.assertRaises(RuntimeError):
                gateway.chat([ChatMessage('user', 'test')])
        self.assertEqual(call.call_args.args[0].full_url,
                         'https://example.invalid/v1/chat/completions')

    def test_dry_run_keeps_incident_open(self):
        gateway = VLLMGateway()
        controller = Controller(vllm_gateway=gateway)
        incident = Incident(node_id='edge-1', kind='gpu_oom', message='OOM')
        controller.incidents.append(incident)
        diagnoser = Diagnoser(controller, gateway)
        diagnoser.dry_run = True
        result = diagnoser.diagnose_once()
        self.assertNotEqual(incident.context.get('status'), 'resolved')
        self.assertEqual(result[0]['source'], 'mock')
        self.assertEqual(controller.actions, [])

    def test_invalid_action_structure_falls_back(self):
        gateway = VLLMGateway('https://example.invalid', 'test')
        diagnoser = Diagnoser(Controller(), gateway)
        incident = Incident(node_id='edge-1', kind='gpu_oom', message='OOM')
        with patch.object(gateway, 'chat', return_value='{"root_cause":"x","actions":"cordon"}'):
            self.assertEqual(diagnoser._rca(incident, {})['source'], 'rule')


if __name__ == '__main__':
    unittest.main()
