import unittest
from tools import (compute_engineering_score, analyze_metrics, analyze_complexity,
                   check_security, analyze_maintainability, check_company_rules)


def data(code='def f():\n    """Return one."""\n    return 1', language='python'):
    return dict(metrics=analyze_metrics(code, language), complexity=analyze_complexity(code, language),
                security=check_security(code, language), maintainability=analyze_maintainability(code, language), language=language)


class ScoringTests(unittest.TestCase):
    def test_clean_documented(self):
        self.assertEqual(compute_engineering_score(data())['overall'], 100)
    def test_critical_cap(self):
        d=data(); d['security']=[{'severity':'critical'}]
        r=compute_engineering_score(d); self.assertEqual(r['overall'],29); self.assertEqual(r['score_cap'],29)
    def test_high_cap(self):
        d=data(); d['security']=[{'severity':'high'}]
        self.assertEqual(compute_engineering_score(d)['overall'],59)
    def test_medium_cap(self):
        d=data(); d['security']=[{'severity':'medium'}]
        self.assertEqual(compute_engineering_score(d)['score_cap'],74)
    def test_invalid(self):
        self.assertEqual(compute_engineering_score(data('def f('))['verdict'],'incomplete')
    def test_empty(self):
        self.assertLessEqual(compute_engineering_score(data(''))['overall'],39)
    def test_comment_only(self):
        self.assertEqual(compute_engineering_score(data('# hello'))['verdict'],'incomplete')
    def test_partial_data(self):
        self.assertEqual(compute_engineering_score({})['verdict'],'incomplete')
    def test_documentation_not_double_counted(self):
        r=compute_engineering_score(data('def f():\n    return 1'))
        c={x['name']:x['score'] for x in r['categories']}
        self.assertEqual(c['Maintainability'],100); self.assertEqual(c['Documentation'],0)
    def test_comment_padding(self):
        a=data('def f():\n    return 1'); b=data('def f():\n    return 1\n'+'# comment\n'*30)
        self.assertEqual(compute_engineering_score(a)['overall'],compute_engineering_score(b)['overall'])
    def test_no_functions(self):
        r=compute_engineering_score(data('x = 1'))
        self.assertNotIn('Documentation',[c['name'] for c in r['categories']])
        self.assertEqual(sum(c['weight_pct'] for c in r['categories']),100)
    def test_rules_weight(self):
        r=compute_engineering_score(data(),{'rules_checked':2,'rules_passed':1})
        self.assertEqual(r['categories'][-1],{'name':'Company Rules','score':50,'weight_pct':10})
    def test_no_rules(self):
        self.assertEqual(compute_engineering_score(data(),{'rules_checked':0}),compute_engineering_score(data()))
    def test_weight_reproduction(self):
        for code in ['x = 1','def f():\n    return 1','import os\nos.system(command)']:
            for rules in [None,{'rules_checked':3,'rules_passed':1}]:
                r=compute_engineering_score(data(code),rules)
                self.assertEqual(sum(c['weight_pct'] for c in r['categories']),100)
                self.assertEqual(r['weighted_score'],round(sum(c['score']*c['weight_pct'] for c in r['categories'])/100))
                self.assertEqual(r['overall'],min(r['weighted_score'],r['score_cap']))
    def test_monotonic_security(self):
        d=data(); scores=[]
        for severity in ['low','medium','high','critical']:
            d['security']=[{'severity':severity}]; scores.append(compute_engineering_score(d)['overall'])
        self.assertEqual(scores,sorted(scores,reverse=True))
    def test_other_languages(self):
        for lang,code in [('java','public class Demo {}'),('c','#include <stdio.h>\nint main() {return 0;}'),('cpp','#include <iostream>\nint main() {return 0;}')]:
            r=compute_engineering_score(data(code,lang)); self.assertTrue(any('heuristic' in n for n in r['notes']))
            self.assertTrue(0<=r['overall']<=100)
    def test_version(self):
        self.assertEqual(compute_engineering_score(data())['scoring_version'],'3.0')
    def test_many_findings(self):
        d=data(); d['security']=[{'severity':'critical'}]*20
        r=compute_engineering_score(d); self.assertEqual(r['categories'][0]['score'],0); self.assertGreaterEqual(r['overall'],0)

if __name__=='__main__': unittest.main()
