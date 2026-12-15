import json
import unittest
from pathlib import Path
from evaluation.run_benchmark import evaluate


class EvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads((Path(__file__).resolve().parents[1]/'evaluation'/'cases.json').read_text(encoding='utf-8'))
        cls.report = evaluate(cls.cases)

    def test_unique_ids(self):
        self.assertEqual(len({c['id'] for c in self.cases}), len(self.cases))

    def test_case_count(self):
        self.assertEqual(len(self.report['cases']), 37)

    def test_security_baseline_no_regression(self):
        m = self.report['metrics']['security']
        self.assertGreaterEqual(m['tp'], 7)
        self.assertLessEqual(m['fp'], 0)
        self.assertLessEqual(m['fn'], 3)

    def test_maintainability_baseline_no_regression(self):
        m = self.report['metrics']['maintainability']
        self.assertGreaterEqual(m['tp'], 7)
        self.assertLessEqual(m['fp'], 0)
        self.assertLessEqual(m['fn'], 2)

    def test_complexity_baseline(self):
        m = self.report['metrics']['complexity']
        self.assertEqual(m['exact_matches'], m['cases'])

    def test_metric_math(self):
        for name in ('security','maintainability'):
            m = self.report['metrics'][name]
            tp, fp, fn = (m[k] for k in ('tp','fp','fn'))
            self.assertAlmostEqual(m['precision'], tp/(tp+fp))
            self.assertAlmostEqual(m['recall'], tp/(tp+fn))
            self.assertAlmostEqual(m['f1'], 2*tp/(2*tp+fp+fn))

    def test_empty_metrics(self):
        m = evaluate([])['metrics']['security']
        self.assertIsNone(m['precision'])
        self.assertIsNone(m['recall'])
        self.assertIsNone(m['f1'])

    def test_misses_not_hidden(self):
        r = evaluate([{'id':'intentional-miss','kind':'security','code':'x=1','expected':[['example','high',1]]}])
        self.assertEqual(r['metrics']['security']['fn'], 1)
        self.assertFalse(r['cases'][0]['passed'])

    def test_false_positives_counted(self):
        r = evaluate([{'id':'unexpected','kind':'security','code':'eval(x)','expected':[]}])
        self.assertEqual(r['metrics']['security']['fp'], 1)

    def test_deterministic(self):
        self.assertEqual(self.report, evaluate(self.cases))

    def test_json_serializable(self):
        self.assertEqual(len(json.loads(json.dumps(self.report))['cases']), 37)

    def test_never_executes_snippet(self):
        r = evaluate([{'id':'static','kind':'security','code':'raise RuntimeError("not executed")','expected':[]}])
        self.assertTrue(r['cases'][0]['passed'])
