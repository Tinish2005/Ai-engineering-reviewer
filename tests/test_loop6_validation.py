import unittest
from tools.refactor_validation import validate_refactor


def review(score=70, language='python', findings=(), version='v2'):
    return {'type':'review','language':language,'components':[{'type':'score_card','overall':score,'scoring_version':version},{'type':'finding_list','title':'Security','findings':[{'title':t,'severity':s} for t,s in findings]}]}


class ValidationTests(unittest.TestCase):
    original = 'def add(a, b):\n    return a+b\n'
    candidate = 'def add(a, b):\n    """Add two values."""\n    return a+b\n'
    def assess(self, candidate=None, before=None, after=None):
        return validate_refactor(self.original, self.candidate if candidate is None else candidate, before or review(), after or review(80))
    def test_pass(self):
        r=self.assess(); self.assertEqual(r['status'],'static_checks_passed'); self.assertFalse(r['behavior_verified'])
    def test_syntax(self):
        self.assertEqual(self.assess('def add(a,b):\n return (')['status'],'static_checks_failed')
    def test_compile_semantic_syntax(self):
        self.assertEqual(self.assess('return 3')['status'],'static_checks_failed')
    def test_removed_function(self):
        self.assertEqual(self.assess('x = 1')['status'],'static_checks_failed')
    def test_changed_parameters(self):
        self.assertEqual(self.assess('def add(a): return a')['status'],'static_checks_failed')
    def test_async_change(self):
        self.assertEqual(self.assess('async def add(a,b): return a+b')['status'],'static_checks_failed')
    def test_new_security(self):
        self.assertEqual(self.assess(after=review(80,findings=[('risk','medium')]))['status'],'static_checks_failed')
    def test_remaining_high(self):
        f=[('risk','high')]; self.assertEqual(self.assess(before=review(findings=f),after=review(80,findings=f))['status'],'static_checks_failed')
    def test_incomplete(self):
        self.assertEqual(self.assess(after=review(80,findings=[('analysis incomplete','info')]))['status'],'static_checks_failed')
    def test_regression(self):
        self.assertEqual(self.assess(after=review(69))['status'],'static_checks_failed')
    def test_equal_score(self):
        self.assertEqual(self.assess(after=review())['status'],'static_checks_failed')
    def test_unchanged(self):
        self.assertEqual(self.assess(self.original)['status'],'static_checks_failed')
    def test_language_change(self):
        self.assertEqual(self.assess(after=review(80,'java'))['status'],'static_checks_failed')
    def test_other_language_partial(self):
        r=validate_refactor('int main(){}','int main(){return 0;}',review(language='c'),review(80,'c')); self.assertEqual(r['status'],'partial_static_checks')
    def test_rubric_change(self):
        self.assertEqual(self.assess(after=review(80,version='v3'))['status'],'static_checks_failed')
    def test_no_execution(self):
        r=self.assess(self.candidate+'\nraise RuntimeError("do not execute")'); self.assertFalse(r['behavior_verified'])
    def test_missing_review(self):
        with self.assertRaises(ValueError): validate_refactor(self.original,self.candidate,review(),{'type':'error'})
    def test_behavior_not_proven(self):
        r=self.assess('def add(a,b): return 0'); self.assertFalse(r['behavior_verified'])


class EndpointTests(unittest.TestCase):
    def test_endpoint_contract(self):
        import importlib.util
        if not all(importlib.util.find_spec(name) for name in ("flask", "flask_cors")):
            self.skipTest("Flask or Flask-CORS unavailable")
        import sys
        from pathlib import Path
        from unittest.mock import Mock, patch
        mcp = Mock()
        history = Mock()
        with patch.dict(sys.modules, {'mcp_client':mcp, 'tools.history':history, 'tools.pdf_exporter':Mock(), 'tools.exporter':Mock()}), patch('atexit.register'):
            spec = importlib.util.spec_from_file_location('loop6_app', Path(__file__).resolve().parents[1]/'app.py')
            mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            client = mod.app.test_client()
            mcp.call_tool.side_effect = [review(), {"type": "generated_code", "code": ValidationTests.candidate}, review(80)]
            response = client.post('/refactor', json={'code':ValidationTests.original})
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json['type'],'refactor_assessment')
            self.assertFalse(response.json['validation']['behavior_verified'])
            mcp.call_tool.side_effect = [review(), RuntimeError('secret')]
            response = client.post('/refactor', json={'code':ValidationTests.original})
            self.assertEqual(response.status_code,502)
            self.assertNotIn('secret',response.json['message'])
