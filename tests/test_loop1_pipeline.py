import importlib.util
import sys
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch


class PipelineTests(unittest.TestCase):
    def test_review_contract_with_external_services_mocked(self):
        ai = ModuleType('ai_layer')
        ai.generate_review_reasoning = Mock(return_value={'summary': 'Mock review'})
        telemetry = ModuleType('langfuse_client')
        telemetry.langfuse = Mock()
        with patch.dict(sys.modules, {'ai_layer': ai, 'langfuse_client': telemetry}):
            spec = importlib.util.spec_from_file_location('loop1_core', Path(__file__).resolve().parents[1] / 'core.py')
            core = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(core)
            with patch.object(core, 'save_review') as save:
                result = core.run_review('import os\npassword = "example123"\ndef process_data(command):\n    os.system(command)\n    return eval("10+20")\n')
                self.assertEqual(result['type'], 'review')
                self.assertEqual(len(result['components']), 7)
                security = next(c for c in result['components'] if c['title'] == 'Security')
                self.assertEqual(len(security['findings']), 3)
                self.assertEqual({f['severity'] for f in security['findings']}, {'high', 'medium'})
                save.assert_called_once()
                ai.generate_review_reasoning.assert_called_once()
                telemetry.langfuse.create_event.assert_called_once()
