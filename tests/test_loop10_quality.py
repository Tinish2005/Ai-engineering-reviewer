import unittest
from unittest.mock import Mock
from tools import (analyze_metrics, analyze_complexity, analyze_maintainability,
                   check_security, check_company_rules, compute_engineering_score, detect_language)
from tools.refactor_validation import validate_refactor
from tools.refactor_retry import retry_if_needed
from tools.exporter import export_json, export_markdown


def review(source, language=None):
    language = language or detect_language(source)
    d = dict(language=language, metrics=analyze_metrics(source, language),
             complexity=analyze_complexity(source, language), security=check_security(source, language),
             maintainability=analyze_maintainability(source, language))
    rules = check_company_rules(source, d)
    score = compute_engineering_score(d, rules)
    return {'type':'review', 'language':language, 'components':[
        dict(score, type='score_card', title='Engineering Score'),
        dict(rules, type='rule_check_card', title='Company Rules'),
        dict(type='finding_list', title='Security', findings=d['security']),
        dict(type='finding_list', title='Maintainability', findings=d['maintainability']['findings'])]}


def card(r, kind):
    return next(c for c in r['components'] if c['type'] == kind)


def score(source, language=None):
    return card(review(source, language), 'score_card')['overall']


CLEAN = 'def f(x):\n    """Return x."""\n    return x'
UNSAFE = 'import os\ndef f(command):\n    """Run command."""\n    os.system(command)'
DELETED = 'def f(command):\n    """Run command."""\n    pass'


class QualityTests(unittest.TestCase):
    def test_score_levels(self):
        moderate = 'def f(x):\n    """Return x."""\n    try:\n        return x\n    except Exception:\n        pass'
        critical = 'def f(x):\n    """Evaluate input."""\n    return eval(x)'
        self.assertEqual(score(CLEAN), 100)
        self.assertLessEqual(score(moderate), 79)
        self.assertLessEqual(score(UNSAFE), 59)
        self.assertLessEqual(score(critical), 29)
        self.assertGreater(score(CLEAN), score(moderate))
        self.assertGreater(score(moderate), score(UNSAFE))
        self.assertGreater(score(UNSAFE), score(critical))

    def test_comments_and_strings_not_calls(self):
        source = '# eval(x)\n# exec(x)\n# os.system(x)\ndef f():\n    """Example."""\n    return "eval(x) and os.system(x)"'
        r = review(source)
        self.assertEqual(score(source), 100)
        self.assertEqual(card(r, 'rule_check_card')['rules_passed'], 7)

    def test_real_forbidden_alias_and_spacing(self):
        source = 'import os as o\ndef f(command):\n    o.system (command)'
        rule = next(r for r in card(review(source), 'rule_check_card')['results'] if r['rule']=='forbidden_calls')
        self.assertEqual(rule['status'], 'fail')
        self.assertEqual(rule['findings'][0]['location']['line'], 3)

    def test_shadowed_eval_not_builtin(self):
        r = review('def f(eval):\n    """Call provided function."""\n    return eval(1)')
        self.assertEqual(card(r, 'rule_check_card')['rules_failed'], 0)

    def test_ambiguous_simple_python(self):
        self.assertEqual(detect_language('x = 1'), 'python')
        self.assertEqual(detect_language('eval(user_input)'), 'python')

    def test_java_unsupported_rules(self):
        source = 'public class X { public int f(int a) { if(a>0){return 1;} else if(a<0){return 2;} return 0; } }'
        r = review(source, 'java'); rules=card(r, 'rule_check_card')
        self.assertGreater(rules['rules_not_checked'], 0)
        self.assertEqual(rules['rules_checked'], rules['rules_passed']+rules['rules_failed'])
        self.assertEqual(next(x for x in rules['results'] if x['rule']=='max_cyclomatic_complexity')['status'], 'not_checked')
        self.assertLessEqual(score(source, 'java'), 85)

    def test_c_documentation_unavailable(self):
        r = card(review('int main() { return 0; }','c'), 'rule_check_card')
        self.assertEqual(next(x for x in r['results'] if x['rule']=='min_docstring_coverage_pct')['status'], 'not_checked')

    def test_c_lexical_complexity(self):
        c = 'int f(int a, int b) { if(a && b) { return 1; } return 0; }'
        d = analyze_complexity(c,'c')
        self.assertEqual(d['cyclomatic']['max'],3)
        self.assertEqual(d, analyze_complexity(c+'\n// if while &&\n/* case */','c'))

    def test_c_family_security_comment(self):
        c = 'int main(){ /* system(command); */ const char *s="strcpy(a,b)"; return 0; }'
        self.assertEqual(check_security(c,'c'),[])
        self.assertEqual(check_security(c,'cpp'),[])

    def test_c_unchecked_scanf(self):
        unsafe = 'void f() { char name[20]; scanf("%19s", name); }'
        safe = 'void f() { char name[20]; if (scanf("%19s", name) != 1) return; }'
        self.assertIn('Unchecked scanf() result', [f['title'] for f in check_security(unsafe,'c')])
        self.assertNotIn('Unchecked scanf() result', [f['title'] for f in check_security(safe,'c')])
        self.assertLess(score(unsafe,'c'), score(safe,'c'))

    def test_unused_parameter(self):
        self.assertIn('Possibly unused parameter: command', [f['title'] for f in analyze_maintainability(DELETED,'python')['findings']])

    def test_no_change_clean(self):
        r=review(CLEAN)
        self.assertEqual(validate_refactor(CLEAN,CLEAN,r,r)['status'],'no_changes')

    def test_no_change_unsafe(self):
        r=review(UNSAFE)
        self.assertEqual(validate_refactor(UNSAFE,UNSAFE,r,r)['status'],'static_checks_failed')

    def test_removed_side_effect_rejected(self):
        r=validate_refactor(UNSAFE,DELETED,review(UNSAFE),review(DELETED))
        self.assertEqual(r['status'],'static_checks_failed')
        self.assertTrue(any(c['name']=='Potential behavior change' and c['status']=='fail' for c in r['checks']))
        self.assertFalse(r['behavior_verified'])

    def test_truncation_warning(self):
        original='void f(char *a, char *b){strcpy(a,b);}'
        candidate='void f(char *a, char *b){strncpy(a,b,5);}'
        r=validate_refactor(original,candidate,review(original,'c'),review(candidate,'c'))
        self.assertTrue(any(c['name']=='Potential input truncation' for c in r['checks']))

    def test_retry_no_changes(self):
        r=review(CLEAN); v=validate_refactor(CLEAN,CLEAN,r,r); call=Mock()
        _,_,v=retry_if_needed(call,CLEAN,r,CLEAN,r,v)
        call.assert_not_called(); self.assertFalse(v['regeneration']['attempted'])

    def test_retry_quota(self):
        a,b=review(UNSAFE),review(DELETED); b['components'].append({'type':'ai_summary','reason':'quota_exhausted'})
        call=Mock(); v=validate_refactor(UNSAFE,DELETED,a,b)
        _,_,v=retry_if_needed(call,UNSAFE,a,DELETED,b,v)
        call.assert_not_called(); self.assertEqual(v['regeneration']['outcome'],'quota_exhausted')

    def test_retry_retains_first_failed_candidate(self):
        a,b=review(UNSAFE),review(DELETED); call=Mock(return_value={'type':'generated_code','code':DELETED})
        candidate,_,v=retry_if_needed(call,UNSAFE,a,DELETED,b,validate_refactor(UNSAFE,DELETED,a,b))
        self.assertEqual(candidate,DELETED); self.assertEqual(call.call_count,1)
        self.assertIn('Potential behavior change',call.call_args.args[1]['feedback'])
        self.assertEqual(v['status'],'static_checks_failed')

    def test_retry_accepts_only_passing_candidate(self):
        orig='def f(x):\n    return x'; a=review(orig); b=review(orig)
        call=Mock(side_effect=[{'type':'generated_code','code':CLEAN},review(CLEAN)])
        candidate,_,v=retry_if_needed(call,orig,a,orig,b,validate_refactor(orig,orig,a,b))
        self.assertEqual(candidate,CLEAN); self.assertEqual(call.call_count,2)
        self.assertEqual(v['status'],'static_checks_passed')

    def test_c_no_changes_when_clean_with_limited_coverage(self):
        source='int main(){return 0;}'
        r=review(source,'c')
        v=validate_refactor(source,source,r,r)
        self.assertEqual(v['status'],'no_changes')
        self.assertFalse(v['behavior_verified'])

    def test_invalid_python_not_scored_as_clean(self):
        r=card(review('return 3','python'),'score_card')
        self.assertEqual(r['verdict'],'incomplete')
        self.assertLessEqual(r['overall'],19)

    def test_c_removed_system_requires_review(self):
        a='void f(char *c){system(c);}'
        b='void f(char *c){}'
        r=validate_refactor(a,b,review(a,'c'),review(b,'c'))
        self.assertEqual(r['status'],'static_checks_failed')
        self.assertTrue(any(c['name']=='Potential behavior change' for c in r['checks']))

    def test_quality_profiles(self):
        from evaluation.run_quality_profiles import evaluate_profiles
        rows=evaluate_profiles()
        self.assertTrue(all(r['passed'] for r in rows),str(rows))

    def test_exports_include_rubric_and_unchecked_rules(self):
        r=review('int main(){return 0;}','c')
        self.assertIn(b'"scoring_version": "3.0"',export_json(r))
        self.assertIn(b'Rules not checked',export_markdown(r))
        from tools.pdf_exporter import export_pdf
        self.assertTrue(export_pdf(r).startswith(b'%PDF-'))


if __name__ == '__main__': unittest.main()
