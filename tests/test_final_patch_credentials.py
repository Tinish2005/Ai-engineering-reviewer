import unittest
from tools.security import check_security
from tools.scorer import compute_engineering_score


class CredentialFallbackTests(unittest.TestCase):
    def scan(self, code):
        return check_security(code, 'python')

    def test_live_candidate(self):
        findings = self.scan('import os\npassword = os.getenv("APP_PASSWORD", "dummy-password")\napi_key = os.getenv("API_KEY", "dummy-key")')
        self.assertEqual(len(findings), 2)
        self.assertTrue(all(f['title'] == 'Potential hardcoded fallback credential' and f['severity'] == 'high' for f in findings))
        self.assertEqual([f['location']['line'] for f in findings], [2, 3])
        self.assertNotIn('dummy-password', str(findings))
        self.assertNotIn('dummy-key', str(findings))
        score = compute_engineering_score({'metrics': {'code_lines': 3}, 'complexity': {}, 'security': findings, 'maintainability': {}, 'language': 'python'})
        self.assertLessEqual(score['overall'], 49)

    def test_alias_keyword_and_target(self):
        self.assertEqual(len(self.scan('from os import getenv as lookup\npassword = lookup("GENERIC", default="dummy")')), 1)

    def test_environ_get_and_key_only(self):
        self.assertEqual(len(self.scan('from os import environ as env\nvalue = env.get("CLIENT_SECRET", "dummy")')), 1)
        self.assertEqual(len(self.scan('import os\nprint(os.getenv("API_KEY", "dummy"))')), 1)

    def test_annotated_and_dict(self):
        self.assertEqual(len(self.scan('import os\npassword: str = os.getenv("VALUE", "dummy")\nconfig = {"api_key": os.getenv("OTHER", "dummy")}')), 2)

    def test_bytes(self):
        self.assertEqual(len(self.scan('import os\nvalue = os.getenvb(b"API_KEY", b"dummy")')), 1)

    def test_safe_defaults(self):
        self.assertEqual(self.scan('import os\npassword = os.getenv("PASSWORD")\napi_key = os.environ["API_KEY"]\nsecret = os.getenv("SECRET", None)\npasswd = os.getenv("PASSWD", "")\nport = os.getenv("PORT", "5000")'), [])

    def test_shadowed_and_unrelated(self):
        self.assertEqual(self.scan('import os\ndef f(os):\n    password = os.getenv("PASSWORD", "dummy")\n    return password\nvalue = config.get("API_KEY", "dummy")'), [])

    def test_comments_and_strings(self):
        self.assertEqual(self.scan('# os.getenv("PASSWORD", "dummy")\nmessage = \'os.getenv("API_KEY", "dummy")\''), [])


if __name__ == '__main__':
    unittest.main()
