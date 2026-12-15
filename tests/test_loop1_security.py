import unittest
from tools.security import check_security
from tools.scorer import compute_engineering_score
from tools.lang_java import check_java_security
from tools.lang_c_cpp import check_c_cpp_security


class SecurityTests(unittest.TestCase):
    def scan(self, code):
        return check_security(code, 'python')

    def test_comments_and_strings(self):
        self.assertEqual(self.scan('# eval(x)\nmessage = "os.system(x) shell=True pickle.load(x)"'), [])

    def test_fixed_eval(self):
        self.assertEqual(self.scan('eval("10 + 20")')[0]['severity'], 'medium')

    def test_dynamic_eval(self):
        self.assertEqual(self.scan('eval (user_input)')[0]['severity'], 'critical')

    def test_alias(self):
        findings = self.scan('import os as operating\nfrom pickle import loads as unpack\noperating.system(cmd)\nunpack(data)')
        self.assertEqual([f['severity'] for f in findings], ['high', 'critical'])
        self.assertEqual([f['location']['line'] for f in findings], [3, 4])

    def test_shadowed_builtin(self):
        self.assertEqual(self.scan('def f(eval):\n    return eval(x)'), [])

    def test_local_import(self):
        self.assertEqual(len(self.scan('def f(cmd):\n    from os import system as run\n    run(cmd)')), 1)

    def test_unrelated_method(self):
        self.assertEqual(self.scan('class Worker:\n    def eval(self):\n        pass\nworker.eval()'), [])

    def test_credentials(self):
        findings = self.scan('password="example123"\napiKey: str = "example456"\nother = "hello"')
        self.assertEqual(len(findings), 2)
        self.assertNotIn('example123', str(findings))
        self.assertNotIn('example456', str(findings))

    def test_env_credentials(self):
        self.assertEqual(self.scan('import os\npassword = os.getenv("PASSWORD")'), [])

    def test_shell(self):
        self.assertEqual(self.scan('import subprocess as sp\nsp.run(cmd, shell = True)')[0]['severity'], 'high')

    def test_arbitrary_executable(self):
        self.assertEqual(self.scan('import subprocess\nimport shlex\nsubprocess.run(shlex.split(command), shell=False)')[0]['title'], 'Potential arbitrary subprocess command')

    def test_fixed_executable(self):
        self.assertEqual(self.scan('import subprocess\nsubprocess.run(["git", "status"], shell=False)'), [])

    def test_invalid_syntax(self):
        self.assertEqual(self.scan('def f(')[0]['title'], 'Python security analysis incomplete')

    def test_unknown_python_snippet(self):
        self.assertEqual(check_security('eval(user_input)')[0]['severity'], 'critical')

    def test_other_languages_unchanged(self):
        java = 'public class Demo { }'
        c = '#include <stdio.h>\nint main() { return 0; }'
        self.assertEqual(check_security(java, 'java'), check_java_security(java))
        self.assertEqual(check_security(c, 'c'), check_c_cpp_security(c))
        self.assertEqual(check_security(c, 'cpp'), check_c_cpp_security(c))

    def test_original_sample_and_score_contract(self):
        code = 'import os\npassword = "admin123"\ndef process_data(data, user, command):\n    os.system(command)\n    x = eval("10 + 20")\n    return x'
        findings = self.scan(code)
        self.assertEqual(len(findings), 3)
        self.assertEqual(set(findings[0]), {'title', 'category', 'severity', 'location', 'reason', 'impact', 'recommendation'})
        score = compute_engineering_score({'security': findings})
        self.assertEqual(score['categories'][0]['score'], 20)


if __name__ == '__main__':
    unittest.main()
