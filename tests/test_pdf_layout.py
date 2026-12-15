"""Regression tests for compact PDF layout without optional PDF-reader dependencies."""
import re
import unittest
from unittest.mock import patch
from reportlab.platypus import SimpleDocTemplate
from tools.pdf_exporter import export_pdf
from test_loop7_exports import assessment, review


def pages(data):
    return len(re.findall(rb'/Type\s*/Page\b', data))


class PDFLayoutTests(unittest.TestCase):
    def test_compact_refactor_layout(self):
        r = assessment()
        for key in ('original_review', 'refactored_review'):
            r[key]['components'].append({'type':'rule_check_card','title':'Company Rules',
                'rules_checked':1,'rules_passed':0,'rules_failed':1,'rules_not_checked':6,
                'results':[{'rule':'max_parameters','threshold':5,'status':'fail','findings':[{
                    'title':'Too many parameters','severity':'medium','location':{'line':1},
                    'reason':'Six parameters','impact':'Readability','recommendation':'Group related values'}]}]})
        self.assertEqual(pages(export_pdf(r)), 5)

    def test_long_source_not_limited_to_five_pages(self):
        r = assessment()
        r['original_code'] = '\n'.join('    print("line %d")' % i for i in range(400))
        self.assertGreater(pages(export_pdf(r)), 5)

    def test_source_escaped_and_tail_preserved(self):
        r = assessment()
        r['original_code'] = '    '+('x'*2000)+'\n    print("<>&")\n    FINAL_SOURCE_MARKER'
        with patch.object(SimpleDocTemplate, 'build', autospec=True) as build:
            export_pdf(r)
            story = build.call_args.args[1]
            plain = '\n'.join(getattr(item,'getPlainText',lambda:'')() for item in story)
        self.assertIn('FINAL_SOURCE_MARKER', plain)
        self.assertIn('<>&', plain)
        self.assertGreaterEqual(plain.count('x'), 2000)

    def test_single_review_is_compact(self):
        self.assertLessEqual(pages(export_pdf(review())), 2)

    def test_long_rule_detail_paginates(self):
        r = assessment()
        r['validation']['checks'][0]['detail'] = 'Long detail. '*1500
        self.assertGreater(pages(export_pdf(r)), 5)
