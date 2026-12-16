import asyncio
import importlib.util
import os
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import trace_support as ts

PARENT = {'trace_id': '1'*32, 'parent_span_id': '2'*16}
ROOT = Path(__file__).resolve().parents[1]


class TraceGroupingTests(unittest.TestCase):
    def test_context_validation(self):
        self.assertEqual(ts.valid_context(PARENT), PARENT)
        for invalid in (None, {}, {'trace_id': '0'*32, 'parent_span_id': '2'*16},
                        {'trace_id':'1'*32,'parent_span_id':'0'*16},
                        {'trace_id':'wrong','parent_span_id':'2'*16}):
            self.assertIsNone(ts.valid_context(invalid))

    def test_context_extraction(self):
        client = Mock()
        client.get_current_trace_id.return_value = PARENT['trace_id']
        client.get_current_observation_id.return_value = PARENT['parent_span_id']
        with patch.object(ts, '_client', return_value=client):
            self.assertEqual(ts.tool_meta(), {'reviewer_trace_context': PARENT})
        self.assertIsNone(ts.incoming_context(Mock()))
        self.assertIsNone(ts.incoming_context(None))

    def test_remote_parent_and_safe_output(self):
        mcp = Mock()
        mcp.get_context.return_value.request_context.meta.model_dump.return_value = {'reviewer_trace_context': PARENT}
        client = Mock(); span = Mock()
        @contextmanager
        def start(**kwargs):
            self.assertEqual(kwargs['trace_context'], PARENT)
            self.assertEqual(kwargs['name'], 'full_review')
            yield span
        client.start_as_current_observation.side_effect = start
        @ts.trace_tool(mcp, 'full_review')
        def review(code):
            return {'type':'review', 'source':code}
        with patch.object(ts, '_client', return_value=client):
            self.assertEqual(review('PRIVATE_SOURCE')['source'], 'PRIVATE_SOURCE')
        span.update.assert_called_once_with(output={'status':'complete'})
        self.assertNotIn('PRIVATE_SOURCE', repr(client.mock_calls))

    def test_direct_mcp_creates_root_without_remote_context(self):
        client = Mock()
        @contextmanager
        def start(**kwargs):
            self.assertNotIn('trace_context', kwargs)
            yield Mock()
        client.start_as_current_observation.side_effect = start
        with patch.object(ts, '_client', return_value=client):
            @ts.trace_tool(None, 'full_review')
            def review(code): return code
            self.assertEqual(review('x'), 'x')

    def test_telemetry_failure_does_not_repeat_operation(self):
        client = Mock(); client.start_as_current_observation.side_effect = RuntimeError('offline')
        fn = Mock(return_value='result')
        with patch.object(ts, '_client', return_value=client):
            wrapped = ts.trace_tool(None, 'full_review')(fn)
            self.assertEqual(wrapped('x'), 'result')
        fn.assert_called_once_with('x')

    def test_http_root_does_not_export_source(self):
        client = Mock(); span = Mock(); flask = ModuleType('flask')
        response = Mock(status_code=200)
        response.get_json.return_value = {'type':'refactor_assessment','original_score':89,'refactored_score':100,'score_delta':11,'original_code':'PRIVATE_SOURCE','validation':{'status':'static_checks_passed','regeneration':{'attempted':False}}}
        flask.make_response = Mock(return_value=response)
        @contextmanager
        def start(**kwargs):
            self.assertEqual(kwargs['name'], 'engineering_refactor')
            yield span
        client.start_as_current_observation.side_effect = start
        with patch.object(ts, '_client', return_value=client), patch.dict(sys.modules, {'flask':flask}):
            @ts.trace_http('engineering_refactor')
            def route(): return response
            self.assertIs(route(), response)
        self.assertEqual(span.update.call_args.kwargs['output']['validation_status'],'static_checks_passed')
        self.assertNotIn('PRIVATE_SOURCE', repr(span.mock_calls))

    def test_client_handoff_includes_metadata_not_arguments(self):
        mcp=ModuleType('mcp'); mcp.ClientSession=Mock()
        stdio=ModuleType('mcp.client.stdio'); stdio.stdio_client=Mock(); stdio.StdioServerParameters=Mock()
        with patch.dict(sys.modules, {'mcp':mcp,'mcp.client':ModuleType('mcp.client'),'mcp.client.stdio':stdio}):
            spec=importlib.util.spec_from_file_location('trace_test_mcp',ROOT/'mcp_client.py'); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        mod._ready.set(); mod._loop=Mock(); mod._session=Mock()
        mod._session.call_tool=AsyncMock(return_value=SimpleNamespace(isError=False,content=[SimpleNamespace(text='{"type":"review"}')]))
        def schedule(coro,loop):
            return Mock(**{'result.return_value':asyncio.run(coro)})
        args={'code':'PRIVATE_SOURCE'}
        with patch.object(mod,'tool_meta',return_value={'reviewer_trace_context':PARENT}), patch.object(mod.asyncio,'run_coroutine_threadsafe',side_effect=schedule):
            self.assertEqual(mod.call_tool('full_review',args),{'type':'review'})
        mod._session.call_tool.assert_awaited_once_with('full_review',arguments=args,meta={'reviewer_trace_context':PARENT})
        self.assertEqual(args,{'code':'PRIVATE_SOURCE'})

    def test_isolation_skips_sdk_construction(self):
        fake = ModuleType('langfuse'); fake.Langfuse = Mock()
        for env, argv in [('false',['python','app.py']), ('true',['python','-m','unittest','discover'])]:
            with patch.dict(os.environ, {'LANGFUSE_TRACING_ENABLED':env,'LANGFUSE_PUBLIC_KEY':'fake','LANGFUSE_SECRET_KEY':'fake'}), patch.object(sys,'orig_argv',argv), patch.dict(sys.modules,{'langfuse':fake}):
                spec=importlib.util.spec_from_file_location('isolation_test',ROOT/'langfuse_client.py'); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
                self.assertIsNone(mod.langfuse)
        fake.Langfuse.assert_not_called()

if __name__ == '__main__':
    unittest.main()
