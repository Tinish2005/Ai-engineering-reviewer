import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from types import ModuleType
from tools import history
from tools.request_guard import validate_code, allowed_origins

class GuardTests(unittest.TestCase):
    def test_wrong_types(self):
        for data in (None, [], 'x', {}, {'code': None}, {'code': 4}, {'code': '   '}):
            with self.assertRaises(ValueError): validate_code(data)
    def test_code_length(self):
        self.assertEqual(validate_code({'code':'x'*30000}), 'x'*30000)
        with self.assertRaises(OverflowError): validate_code({'code':'x'*30001})
    def test_origins(self):
        self.assertEqual(allowed_origins(' *, https://example.com, ,http://localhost:5173'), ['https://example.com','http://localhost:5173'])

class PrivacyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'private'/'history.db'
        p=patch.object(history,'DB_PATH',self.path); p.start(); self.addCleanup(p.stop)
        p=patch.dict(os.environ,{'ENABLE_LOCAL_HISTORY':'false','PORT':''}); p.start(); self.addCleanup(p.stop)
    def test_disabled_default(self):
        history.initialize_database(); history.save_review('Python',70,'secret',{})
        self.assertFalse(self.path.exists()); self.assertEqual(history.get_recent_reviews(),[]); self.assertIsNone(history.get_review(1))
    def test_local_opt_in_no_raw_code(self):
        with patch.dict(os.environ,{'ENABLE_LOCAL_HISTORY':'true'}):
            history.initialize_database(); history.save_review('Python',70,'secret',{'type':'review'})
            self.assertEqual(history.get_recent_reviews()[0]['score'],70)
            self.assertEqual(history.get_review(1)['code'],'')
    def test_deployed_history_denied(self):
        with patch.dict(os.environ,{'ENABLE_LOCAL_HISTORY':'true','PORT':'10000'}):
            history.initialize_database(); history.save_review('Python',70,'secret',{})
            self.assertFalse(self.path.exists()); self.assertIsNone(history.get_review(1))
    def test_existing_db_hidden_not_deleted(self):
        with patch.dict(os.environ,{'ENABLE_LOCAL_HISTORY':'true'}):
            history.initialize_database(); history.save_review('Python',70,'secret',{})
        self.assertTrue(self.path.exists()); self.assertIsNone(history.get_review(1)); self.assertEqual(history.get_recent_reviews(),[])

class TelemetryTests(unittest.TestCase):
    def test_metadata_not_body(self):
        ai=ModuleType('ai_layer'); ai.generate_review_reasoning=Mock(return_value={'summary':'ok'})
        telemetry=ModuleType('langfuse_client'); telemetry.langfuse=Mock()
        def event(*,name,metadata): self.assertEqual(name,'review_analytics'); self.assertIn('engineering_score',metadata); self.assertNotIn('secret-source',str(metadata))
        telemetry.langfuse.create_event.side_effect=event
        with patch.dict(sys.modules,{'ai_layer':ai,'langfuse_client':telemetry}):
            spec=importlib.util.spec_from_file_location('loop9_core',Path(__file__).resolve().parents[1]/'core.py'); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            with patch.object(mod,'save_review'):
                self.assertEqual(mod.run_review('def f():\n    return "secret-source"')['type'],'review')
            telemetry.langfuse.create_event.assert_called_once(); telemetry.langfuse.flush.assert_not_called()
    def test_no_keys(self):
        with patch.dict(os.environ,{'LANGFUSE_SECRET_KEY':'','LANGFUSE_PUBLIC_KEY':''}):
            spec=importlib.util.spec_from_file_location('loop9_telemetry',Path(__file__).resolve().parents[1]/'langfuse_client.py'); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            self.assertIsNone(mod.langfuse)

class EndpointGuardTests(unittest.TestCase):
    def test_endpoint_guards(self):
        if not all(importlib.util.find_spec(x) for x in ('flask','flask_cors')): self.skipTest('Flask dependencies unavailable')
        with patch.dict(sys.modules,{'mcp_client':Mock(),'tools.history':Mock()}),patch('atexit.register'),patch.dict(os.environ,{'ALLOWED_ORIGINS':'http://localhost:5173'}):
            spec=importlib.util.spec_from_file_location('loop9_app',Path(__file__).resolve().parents[1]/'app.py'); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            client=mod.app.test_client()
            self.assertEqual(client.get('/health').json['scope'],'http_only')
            self.assertEqual(client.post('/review',json={'code':5}).status_code,400)
            self.assertEqual(client.post('/review',json={'code':'x'*30001}).status_code,413)
            self.assertEqual(client.get('/health',headers={'Origin':'http://localhost:5173'}).headers.get('Access-Control-Allow-Origin'),'http://localhost:5173')
            self.assertNotIn('Access-Control-Allow-Origin',client.get('/health',headers={'Origin':'https://evil.example'}).headers)
            mod.mcp_client.call_tool.side_effect=RuntimeError('private error')
            r=client.post('/review',json={'code':'x=1'}); self.assertEqual(r.status_code,500); self.assertNotIn('private error',r.get_data(as_text=True))
            self.assertEqual(r.headers['Cache-Control'],'no-store')
            mod.mcp_client.call_tool.side_effect=None
            mod.mcp_client.call_tool.return_value={'type':'review'}
            for _ in range(35):
                self.assertEqual(client.post('/review',json={'code':'x=1'}).status_code,200)
            mod.mcp_client.call_tool.side_effect=lambda name, args: ({'type':'review'} if name=='full_review' else {'type':'generation_unavailable','reason':'quota_exhausted'})
            r=client.post('/refactor',json={'code':'x=1'})
            self.assertEqual(r.status_code,429)
            self.assertEqual(r.json['reason'],'quota_exhausted')
            self.assertIn('Try again later',r.json['message'])

class MCPQuotaContractTests(unittest.TestCase):
    def test_refactor_tool_envelopes(self):
        from types import SimpleNamespace
        ai=ModuleType('ai_layer')
        class GenerationUnavailable(RuntimeError): pass
        class QuotaExhausted(GenerationUnavailable): pass
        ai.GenerationUnavailable=GenerationUnavailable; ai.QuotaExhausted=QuotaExhausted
        ai.generate_review_reasoning=Mock(); ai.generate_fixed_code=Mock(return_value='x=2')
        core=ModuleType('core'); core.run_review=Mock()
        fastmcp=ModuleType('mcp.server.fastmcp')
        fastmcp.FastMCP=lambda name: SimpleNamespace(tool=lambda: lambda fn: fn)
        with patch.dict(sys.modules,{'ai_layer':ai,'core':core,'mcp':ModuleType('mcp'),'mcp.server':ModuleType('mcp.server'),'mcp.server.fastmcp':fastmcp}):
            spec=importlib.util.spec_from_file_location('loop9_server',Path(__file__).resolve().parents[1]/'server.py'); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        self.assertEqual(mod.generate_refactored_code('x=1'),{'type':'generated_code','code':'x=2'})
        ai.generate_fixed_code.side_effect=QuotaExhausted('private')
        self.assertEqual(mod.generate_refactored_code('x=1'),{'type':'generation_unavailable','reason':'quota_exhausted'})
        ai.generate_fixed_code.side_effect=GenerationUnavailable('private')
        self.assertEqual(mod.generate_refactored_code('x=1'),{'type':'generation_unavailable','reason':'generation_unavailable'})
