import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch


class AITests(unittest.TestCase):
    def setUp(self):
        google = ModuleType('google')
        google.genai = SimpleNamespace(Client=Mock())
        with patch.dict(sys.modules, {'google': google}):
            spec = importlib.util.spec_from_file_location('loop5_ai', Path(__file__).resolve().parents[1] / 'ai_layer.py')
            self.ai = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self.ai)
        self.ai.client = Mock()
        self.call = self.ai.client.models.generate_content
        self.env = patch.dict(os.environ, {'GEMINI_MODEL': 'primary', 'GEMINI_FALLBACK_MODEL': 'fallback'})
        self.env.start(); self.addCleanup(self.env.stop)
        self.sleep = patch.object(self.ai.time, 'sleep'); self.sleep.start(); self.addCleanup(self.sleep.stop)
        self.finding = {'title': 'Risk', 'severity': 'high', 'reason': 'Reason', 'impact': 'Impact', 'recommendation': 'Fix'}
        self.data = {'security': [self.finding]}

    def response(self, data):
        return SimpleNamespace(text=json.dumps(data))

    def error(self, code):
        e = RuntimeError('secret provider details'); e.code = code; return e

    def good(self):
        return {'summary': 'Review', 'priority_issues': [{k: self.finding[k] for k in self.ai.ISSUE_FIELDS}], 'suggestions': [{'area': 'Security', 'recommendation': 'Fix', 'related_issue': 'Risk'}]}

    def test_valid_schema(self):
        self.call.return_value = self.response(self.good())
        r = self.ai.generate_review_reasoning(self.data)
        self.assertEqual(r['status'], 'ai_generated'); self.assertEqual(r['model'], 'primary')
        self.assertEqual(self.call.call_args.kwargs['config']['response_mime_type'], 'application/json')

    def test_retry_fallback(self):
        self.call.side_effect = [self.error(503), self.error(503), self.response(self.good())]
        self.assertEqual(self.ai.generate_review_reasoning(self.data)['model'], 'fallback')
        self.assertEqual([c.kwargs['model'] for c in self.call.call_args_list], ['primary','primary','fallback'])

    def test_404_fallback(self):
        self.call.side_effect = [self.error(404), self.response(self.good())]
        self.assertEqual(self.ai.generate_review_reasoning(self.data)['model'], 'fallback')

    def test_403_no_retry(self):
        self.call.side_effect = self.error(403)
        r = self.ai.generate_review_reasoning(self.data)
        self.assertEqual(r['status'], 'deterministic_fallback'); self.assertEqual(self.call.call_count, 1)
        self.assertNotIn('secret provider', str(r))

    def test_quota_review_notice(self):
        self.call.side_effect = self.error(429)
        r = self.ai.generate_review_reasoning(self.data)
        self.assertEqual(r['reason'], 'quota_exhausted')
        self.assertEqual(r['status'], 'deterministic_fallback')
        self.assertEqual(self.call.call_count, 1)
        self.assertIn('Try again later', r['summary'])

    def test_quota_refactor_stops(self):
        self.call.side_effect = self.error(429)
        with self.assertRaises(self.ai.QuotaExhausted):
            self.ai.generate_fixed_code('x=1', self.data)
        self.assertEqual(self.call.call_count, 1)

    def test_outage_fallback(self):
        self.call.side_effect = self.error(503)
        r = self.ai.generate_review_reasoning(self.data)
        self.assertEqual(self.call.call_count, 3); self.assertEqual(r['priority_issues'][0]['title'], 'Risk')

    def test_malformed_json_retry(self):
        self.call.side_effect = [SimpleNamespace(text='broken'), self.response(self.good())]
        self.assertEqual(self.ai.generate_review_reasoning(self.data)['status'], 'ai_generated')
        self.assertEqual(self.call.call_count, 2)

    def test_wrong_types(self):
        self.call.return_value = self.response({'summary': 'x', 'priority_issues': {}, 'suggestions': []})
        self.assertEqual(self.ai.generate_review_reasoning(self.data)['status'], 'deterministic_fallback')

    def test_unknown_severity(self):
        data = self.good(); data['priority_issues'][0]['severity'] = 'extreme'
        self.call.return_value = self.response(data)
        self.assertEqual(self.ai.generate_review_reasoning(self.data)['status'], 'deterministic_fallback')

    def test_hallucinated_title(self):
        data = self.good(); data['priority_issues'][0]['title'] = 'Invented'
        self.call.return_value = self.response(data)
        self.assertEqual(self.ai.generate_review_reasoning(self.data)['status'], 'deterministic_fallback')

    def test_missing_serious_finding(self):
        self.call.return_value = self.response({'summary': 'Review', 'priority_issues': [], 'suggestions': []})
        self.assertEqual(self.ai.generate_review_reasoning(self.data)['priority_issues'][0]['title'], 'Risk')

    def test_refactor_success(self):
        self.call.return_value = self.response({'code': 'int main() { return 0; }'})
        self.assertEqual(self.ai.generate_fixed_code('int main() {}', {'language': 'c'}), 'int main() { return 0; }')
        self.assertIn('original programming language', self.call.call_args.kwargs['config']['system_instruction'])

    def test_refactor_failure_raises(self):
        self.call.side_effect = self.error(503)
        with self.assertRaises(self.ai.GenerationUnavailable): self.ai.generate_fixed_code('x=1', {})

    def test_empty_code_rejected(self):
        self.call.return_value = self.response({'code': ' '})
        with self.assertRaises(self.ai.GenerationUnavailable): self.ai.generate_fixed_code('x=1', {})

    def test_rules_in_fallback(self):
        self.call.side_effect = self.error(403)
        r = self.ai.generate_review_reasoning({'rule_check': {'results': [{'status': 'fail', 'findings': [self.finding]}]}})
        self.assertEqual(r['suggestions'][0]['area'], 'Rules')

    def test_missing_key(self):
        self.ai.client = None
        with patch.dict(os.environ, {'GEMINI_API_KEY': ''}):
            self.assertEqual(self.ai.generate_review_reasoning(self.data)['status'], 'deterministic_fallback')

    def test_fenced_json(self):
        self.call.return_value = SimpleNamespace(text='```json\n'+json.dumps(self.good())+'\n```')
        self.assertEqual(self.ai.generate_review_reasoning(self.data)['status'], 'ai_generated')

    def test_mcp_error_contract(self):
        # Exercise the real call_tool with fake MCP modules and future.
        mcp = ModuleType('mcp'); mcp.ClientSession = Mock(); mcp.StdioServerParameters = Mock()
        client = ModuleType('mcp.client'); stdio = ModuleType('mcp.client.stdio'); stdio.stdio_client = Mock(); stdio.StdioServerParameters = Mock()
        with patch.dict(sys.modules, {'mcp': mcp, 'mcp.client': client, 'mcp.client.stdio': stdio}):
            spec = importlib.util.spec_from_file_location('loop5_mcp', Path(__file__).resolve().parents[1] / 'mcp_client.py')
            mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        mod._ready.set(); mod._loop = Mock(); mod._session = Mock()
        def schedule(coro, loop):
            coro.close(); return Mock(**{'result.return_value': SimpleNamespace(isError=True, content=[])})
        with patch.object(mod.asyncio, 'run_coroutine_threadsafe', side_effect=schedule):
            with self.assertRaises(RuntimeError): mod.call_tool('generate_refactored_code', {})
