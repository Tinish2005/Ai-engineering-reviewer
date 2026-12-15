import unittest
from tools.maintainability import analyze_maintainability
from tools.lang_java import analyze_java_maintainability
from tools.lang_c_cpp import analyze_c_maintainability
from tools.scorer import compute_engineering_score

class MaintainabilityTests(unittest.TestCase):
    def scan(self, code):
        return analyze_maintainability(code, 'python')
    def titles(self, code):
        return [f['title'] for f in self.scan(code)['findings']]
    def test_bare_silent(self):
        self.assertEqual(self.titles('try:\n    work()\nexcept:\n    pass'), ['Bare except with silent failure'])
    def test_bare_logged(self):
        self.assertIn('Bare except', self.titles('try:\n    work()\nexcept:\n    log()'))
    def test_typed_silent(self):
        self.assertIn('Silent exception handling', self.titles('try:\n    work()\nexcept ValueError:\n    pass'))
    def test_typed_recovery(self):
        self.assertEqual(self.titles('try:\n    work()\nexcept ValueError:\n    recover()'), [])
    def test_unused_local(self):
        self.assertIn('Possibly unused local variable: unused', self.titles('def f():\n    """Doc."""\n    unused = 1\n    return 2'))
    def test_used_local(self):
        self.assertEqual(self.titles('def f():\n    """Doc."""\n    value = 1\n    return value'), [])
    def test_closure(self):
        self.assertNotIn('Possibly unused local variable: value', self.titles('def f():\n    value = 1\n    def g():\n        return value\n    return g'))
    def test_globals_and_dynamic(self):
        self.assertNotIn('Possibly unused local variable: value', self.titles('def f():\n    global value\n    value = 1'))
        self.assertNotIn('Possibly unused local variable: value', self.titles('def f():\n    value = 1\n    return locals()'))
    def test_module_exports(self):
        self.assertEqual(self.titles('password = "example123"'), [])
        self.assertEqual(self.titles('from m import x as x\nfrom __future__ import annotations'), [])
        self.assertEqual(self.titles('from m import x\n__all__ = ["x"]'), [])
    def test_import_exact_name(self):
        self.assertIn('Possibly unused import: os', self.titles('import os\nmessage = "os"\n# os\nother = 1'))
        self.assertEqual(self.titles('import os\nprint(os.name)'), [])
    def test_todo_comment_only(self):
        self.assertEqual(self.titles('message = "TODO"\n# FIXME: fix'), ['Unresolved TODO/FIXME'])
    def test_file_manual(self):
        self.assertIn('Manual file resource management', self.titles('def f():\n    handle = open("out")\n    handle.read()\n    handle.close()'))
    def test_file_context(self):
        self.assertNotIn('Manual file resource management', self.titles('def f():\n    with open("out") as handle:\n        return handle.read()'))
    def test_shadowed_open(self):
        self.assertNotIn('Manual file resource management', self.titles('def f(open):\n    handle = open("out")\n    handle.close()'))
    def test_parameter_count(self):
        self.assertIn('Too many parameters in f()', self.titles('def f(a,b,/,c,d,*args,e,**kwargs):\n    pass'))
    def test_docstring_coverage(self):
        self.assertEqual(self.scan('def f():\n    """Doc."""\n    pass\nasync def g():\n    pass')['docstring_coverage_pct'], 50.0)
    def test_invalid_syntax(self):
        r = self.scan('def f(')
        self.assertIsNone(r['docstring_coverage_pct'])
        self.assertIn('Python maintainability analysis incomplete', [f['title'] for f in r['findings']])
    def test_duplicate_no_secret(self):
        r = self.scan('password = "example-long-secret-value"\n'*3)
        self.assertIn('Repeated statement detected', [f['title'] for f in r['findings']])
        self.assertNotIn('example-long-secret-value', str(r))
    def test_other_languages(self):
        java = 'public class Demo { }'
        c = '#include <stdio.h>\nint main() { return 0; }'
        self.assertEqual(analyze_maintainability(java,'java'), analyze_java_maintainability(java))
        for lang in ('c','cpp'):
            self.assertEqual(analyze_maintainability(c,lang), analyze_c_maintainability(c))
    def test_contract_score(self):
        r = self.scan('def f():\n    x = 1\n    try:\n        work()\n    except:\n        pass')
        self.assertEqual(set(r), {'docstring_coverage_pct','findings'})
        for f in r['findings']:
            self.assertEqual(set(f), {'title','category','severity','location','reason','impact','recommendation'})
        score = compute_engineering_score({'maintainability':r})
        self.assertEqual(next(c['score'] for c in score['categories'] if c['name']=='Maintainability'),67)

if __name__ == '__main__': unittest.main()
