"""Telemetry contracts; all provider and telemetry calls are mocked."""
import importlib.util
import json
import os
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch


class Observation:
    def __init__(self, start):
        self.start = start
        self.fields = {}
        self.closed = False

    def update(self, **fields):
        self.fields.update(fields)


class TelemetryTests(unittest.TestCase):
    def setUp(self):
        google = ModuleType('google')
        google.genai = SimpleNamespace(Client=Mock())
        with patch.dict(sys.modules, {'google': google}):
            spec = importlib.util.spec_from_file_location('telemetry_ai', Path(__file__).resolve().parents[1] / 'ai_layer.py')
            self.ai = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self.ai)
        self.ai.client = Mock()
        self.call = self.ai.client.models.generate_content
        self.observations = []
        self.telemetry = ModuleType('langfuse_client')
        self.telemetry.langfuse = Mock()
        self.telemetry.langfuse.start_as_current_observation.side_effect = self.observe
        self.mocks = [patch.dict(sys.modules, {'langfuse_client': self.telemetry}),
                      patch.dict(os.environ, {'GEMINI_MODEL': 'primary', 'GEMINI_FALLBACK_MODEL': 'fallback', 'LANGFUSE_TRACING_ENVIRONMENT': 'test'}),
                      patch.object(self.ai.time, 'sleep')]
        for m in self.mocks:
            m.start(); self.addCleanup(m.stop)
        self.good_review = {'summary': 'PRIVATE_MODEL_OUTPUT', 'priority_issues': [], 'suggestions': []}

    @contextmanager
    def observe(self, **kwargs):
        observation = Observation(kwargs)
        self.observations.append(observation)
        try:
            yield observation
        finally:
            observation.closed = True

    def response(self, data, usage=True):
        return SimpleNamespace(text=json.dumps(data), model_version='resolved-model', usage_metadata=SimpleNamespace(prompt_token_count=100, candidates_token_count=20, thoughts_token_count=10, total_token_count=130) if usage else None)

    def error(self, status):
        exc = RuntimeError('PRIVATE_PROVIDER_ERROR'); exc.code = status; return exc

    def test_review_usage_privacy_and_latency(self):
        self.call.return_value = self.response(self.good_review)
        self.assertEqual(self.ai.generate_review_reasoning({'private': 'PRIVATE_INPUT'})['status'], 'ai_generated')
        o = self.observations[0]
        self.assertEqual(o.start['input']['operation'], 'review_reasoning')
        self.assertEqual(o.start['metadata']['environment'], 'test')
        self.assertEqual(o.fields['usage_details'], {'input': 100, 'output': 20, 'output_reasoning': 10, 'total': 130})
        self.assertEqual(o.fields['model'], 'resolved-model')
        self.assertEqual(o.fields['output']['actual_model'], 'resolved-model')
        self.assertEqual(o.fields['output']['input_tokens'], 100)
        self.assertEqual(o.fields['output']['output_tokens'], 20)
        self.assertEqual(o.fields['output']['thinking_tokens'], 10)
        self.assertEqual(o.fields['output']['total_tokens'], 130)
        self.assertEqual(o.fields['output']['status'], 'schema_validated')
        self.assertGreaterEqual(o.fields['output']['latency_ms'], 0)
        self.assertNotIn('PRIVATE_', repr((o.start, o.fields)))
        self.assertTrue(o.closed)
        self.assertNotIn('cost_details', o.fields)

    def test_refactor_type_and_validation_feedback(self):
        self.call.return_value = self.response({'code': 'PRIVATE_CANDIDATE = 1'})
        self.assertEqual(self.ai.generate_fixed_code('PRIVATE_SOURCE = 1', {'previous_candidate_validation_feedback': 'PRIVATE_FEEDBACK'}), 'PRIVATE_CANDIDATE = 1')
        o = self.observations[0]
        self.assertEqual(o.start['input']['operation'], 'code_refactoring')
        self.assertTrue(o.start['input']['validation_feedback'])
        self.assertTrue(o.fields['output']['candidate_generated'])
        self.assertNotIn('PRIVATE_', repr((o.start, o.fields)))

    def test_retry_and_fallback(self):
        self.call.side_effect = [self.error(503), self.error(503), self.response(self.good_review)]
        self.assertEqual(self.ai.generate_review_reasoning({})['model'], 'fallback')
        self.assertEqual(len(self.observations), 3)
        self.assertEqual(len({o.start['input']['operation_id'] for o in self.observations}), 1)
        self.assertEqual([o.start['input']['attempt'] for o in self.observations], [1, 2, 3])
        self.assertEqual([o.start['input']['fallback_model'] for o in self.observations], [False, False, True])
        self.assertEqual(self.observations[0].fields['output']['provider_status'], 503)
        self.assertTrue(self.observations[0].fields['output']['retry_scheduled'])
        self.assertEqual(self.observations[0].fields['level'], 'ERROR')
        self.assertNotIn('PRIVATE_PROVIDER_ERROR', repr(self.observations[0].fields))
        self.assertTrue(all(o.closed for o in self.observations))

    def test_404_switch(self):
        self.call.side_effect = [self.error(404), self.response(self.good_review)]
        self.ai.generate_review_reasoning({})
        self.assertEqual(self.observations[0].fields['output']['next_action'], 'switch_model')
        self.assertEqual(self.observations[1].start['model'], 'fallback')

    def test_quota_no_retry(self):
        self.call.side_effect = self.error(429)
        self.assertEqual(self.ai.generate_review_reasoning({})['reason'], 'quota_exhausted')
        self.assertEqual(self.call.call_count, 1)
        self.assertFalse(self.observations[0].fields['output']['retry_scheduled'])

    def test_invalid_json_records_usage(self):
        bad = self.response({}); bad.text = 'PRIVATE_INVALID_JSON'
        self.call.side_effect = [bad, self.response(self.good_review)]
        self.ai.generate_review_reasoning({})
        o = self.observations[0]
        self.assertEqual(o.fields['output']['stage'], 'output_validation')
        self.assertEqual(o.fields['usage_details']['total'], 130)
        self.assertEqual(o.fields['output']['total_tokens'], 130)
        self.assertEqual(o.fields['output']['actual_model'], 'resolved-model')
        self.assertNotIn('PRIVATE_', repr(o.fields))

    def test_grounding_failure_no_retry(self):
        review = dict(self.good_review, priority_issues=[dict(title='Invented', severity='high', reason='r', impact='i')])
        self.call.return_value = self.response(review)
        self.assertEqual(self.ai.generate_review_reasoning({})['reason'], 'invalid_ai_output')
        self.assertEqual(self.call.call_count, 1)
        o = self.observations[0]
        self.assertEqual(o.fields['output']['stage'], 'grounding_validation')
        self.assertEqual(o.fields['output']['reason'], 'grounding_validation_failed')
        self.assertFalse(o.fields['output']['retry_scheduled'])

    def test_missing_usage_not_zero(self):
        self.call.return_value = self.response(self.good_review, usage=False)
        self.ai.generate_review_reasoning({})
        self.assertNotIn('usage_details', self.observations[0].fields)
        self.assertIsNone(self.observations[0].fields['output']['input_tokens'])
        self.assertIsNone(self.observations[0].fields['output']['output_tokens'])

    def test_partial_usage(self):
        r = self.response(self.good_review)
        r.usage_metadata = SimpleNamespace(prompt_token_count=0, candidates_token_count=20, thoughts_token_count=None)
        self.call.return_value = r
        self.ai.generate_review_reasoning({})
        self.assertEqual(self.observations[0].fields['usage_details'], {'input': 0, 'output': 20})

    def test_disabled_telemetry(self):
        self.telemetry.langfuse = None
        self.call.return_value = self.response(self.good_review)
        self.assertEqual(self.ai.generate_review_reasoning({})['status'], 'ai_generated')
        self.assertEqual(self.call.call_count, 1)

    def test_observation_creation_failure(self):
        self.telemetry.langfuse.start_as_current_observation.side_effect = RuntimeError('telemetry offline')
        self.call.return_value = self.response(self.good_review)
        self.assertEqual(self.ai.generate_review_reasoning({})['status'], 'ai_generated')
        self.assertEqual(self.call.call_count, 1)

    def test_observation_update_and_close_failure(self):
        @contextmanager
        def broken(**kwargs):
            yield Mock(**{'update.side_effect': RuntimeError('telemetry update failed')})
            raise RuntimeError('telemetry close failed')
        self.telemetry.langfuse.start_as_current_observation.side_effect = broken
        self.call.return_value = self.response(self.good_review)
        self.assertEqual(self.ai.generate_review_reasoning({})['status'], 'ai_generated')
        self.assertEqual(self.call.call_count, 1)

    def test_missing_key_has_failure_observation(self):
        self.ai.client = None
        with patch.dict(os.environ, {'GEMINI_API_KEY': ''}):
            self.assertEqual(self.ai.generate_review_reasoning({})['reason'], 'provider_not_configured')
        self.assertEqual(self.observations[0].fields['output']['reason'], 'provider_not_configured')
        self.assertFalse(self.observations[0].fields['output']['retry_scheduled'])
        self.assertEqual(self.call.call_count, 0)
