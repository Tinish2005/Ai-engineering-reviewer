import importlib.util
import sys
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch

class MaintainabilityPipelineTests(unittest.TestCase):
    def test_review_includes_new_findings(self):
        ai = ModuleType('ai_layer')
        ai.generate_review_reasoning = Mock(return_value={'summary': 'Mock review'})
        telemetry = ModuleType('langfuse_client')
        telemetry.langfuse = Mock()
        with patch.dict(sys.modules, {'ai_layer': ai, 'langfuse_client': telemetry}):
            spec = importlib.util.spec_from_file_location('loop2_core', Path(__file__).resolve().parents[1] / 'core.py')
            core = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(core)
            code = '''import os
password = "admin123"
def process_data(data, user, command):
    result = []
    if user == "admin":
        if data:
            for i in data:
                if i > 0:
                    if i % 2 == 0:
                        result.append(i * 2)
                    else:
                        result.append(i * 3)
                else:
                    result.append(0)
    os.system(command)
    x = eval("10 + 20")
    try:
        f = open("output.txt", "w")
        f.write(str(result))
        f.close()
    except:
        pass
    return result, x
'''
            with patch.object(core, 'save_review') as save:
                result = core.run_review(code)
            self.assertEqual(len(result['components']), 7)
            m = next(c for c in result['components'] if c['title']=='Maintainability')
            self.assertEqual({f['title'] for f in m['findings']}, {'Missing docstring in process_data()', 'Manual file resource management', 'Bare except with silent failure'})
            self.assertEqual(m['docstring_coverage_pct'], 0)
            score = next(c for c in result['components'] if c['title']=='Engineering Score')
            self.assertEqual(next(c['score'] for c in score['categories'] if c['name']=='Maintainability'), 67)
            self.assertEqual(len(next(c for c in result['components'] if c['title']=='Security')['findings']), 3)
            self.assertEqual(ai.generate_review_reasoning.call_args.args[0]['maintainability']['findings'], m['findings'])
            save.assert_called_once()

if __name__ == '__main__': unittest.main()
