import unittest
from tools.complexity import analyze_complexity
from tools.lang_java import analyze_java_complexity
from tools.lang_c_cpp import analyze_c_complexity
from tools.scorer import compute_engineering_score
from tools.rule_engine import check_company_rules

class ComplexityTests(unittest.TestCase):
    def check(self, code, cyc, cog):
        result = analyze_complexity(code, 'python')
        self.assertEqual((result['cyclomatic']['max'], result['cognitive']['max']), (cyc, cog))
        return result

    def test_simple(self): self.check('def f():\n    return 1', 1, 0)
    def test_empty(self): self.check('', 0, 0)
    def test_nested(self): self.check('def f(a,b):\n    if a:\n        if b:\n            return 1', 3, 3)
    def test_elif(self): self.check('def f(a,b):\n    if a: return 1\n    elif b: return 2\n    else: return 3', 3, 3)
    def test_else_nested(self): self.check('def f(a,b):\n    if a: return 1\n    else:\n        if b: return 2', 3, 4)
    def test_boolean(self): self.check('def f(a,b,c):\n    if a and b and c: return 1', 4, 2)
    def test_mixed_boolean(self): self.check('def f(a,b,c):\n    return a and (b or c)', 3, 2)
    def test_async(self): self.check('async def f(xs):\n    async for x in xs:\n        if x: return x', 3, 3)
    def test_comprehension(self): self.check('def f(xs):\n    return [x for x in xs if x]', 3, 3)
    def test_nested_comprehension(self): self.check('def f(xs):\n    return [(x,y) for x in xs for y in xs if y]', 4, 6)
    def test_match(self): self.check('def f(x):\n    match x:\n        case 1: return 1\n        case 2: return 2\n        case _: return 0', 3, 1)
    def test_guard(self): self.check('def f(x):\n    match x:\n        case y if y: return y\n        case _: return 0', 2, 3)
    def test_nested_scope(self):
        r = self.check('def outer():\n    def inner(x):\n        if x: return 1\n    return inner', 2, 1)
        self.assertEqual([x['value'] for x in r['cyclomatic']['per_function']], [1,2])
    def test_lambda(self): self.check('def f():\n    return lambda x: 1 if x else 0', 2, 1)
    def test_module(self): self.check('if x:\n    for y in z: pass', 3, 3)
    def test_class(self): self.check('class A:\n    if x: y = 2\n    def f(self): return 1', 2, 1)
    def test_exceptions(self): self.check('def f():\n    try: work()\n    except ValueError: pass\n    except TypeError: pass', 3, 2)
    def test_invalid(self):
        self.assertEqual(self.check('def f(', 0, 0)['verdict'], 'unparseable')
    def test_languages(self):
        for lang, fn in [('java', analyze_java_complexity), ('c', analyze_c_complexity), ('cpp', analyze_c_complexity)]:
            code = 'int f() { if (x) return 1; return 0; }'
            self.assertEqual(analyze_complexity(code, lang), fn(code))
    def test_rule_score_contract(self):
        code = 'def f(x):\n' + ''.join('    if x: pass\n' for _ in range(12))
        r = self.check(code, 13, 12)
        self.assertEqual(r['verdict'], 'complex')
        self.assertEqual(len(r['findings']), 1)
        data = {'complexity': r}
        rules = check_company_rules(code, data, {'max_cyclomatic_complexity': 10})
        self.assertEqual(rules['rules_failed'], 1)
        self.assertLess(compute_engineering_score(data, rules)['categories'][1]['score'], 100)
