import json
import unittest
from tools.exporter import export_json, export_markdown
from tools.pdf_exporter import export_pdf


def review(score=56):
    return {'type':'review','language':'python','components':[{'type':'score_card','title':'Engineering Score','overall':score,'categories':[{'name':'Security','score':62}]},{'type':'finding_list','title':'Security','findings':[{'title':'Unsafe <call> & input','severity':'high','recommendation':'Fix the input'}]},{'type':'ai_summary','title':'AI Reasoning','status':'fallback','summary':'No model available'}]}


def assessment():
    return {'type':'refactor_assessment','original_review':review(),'refactored_review':review(61),'original_code':'def f():\n    return "<x> & ```"','refactored_code':'def f():\n    return 1','original_score':56,'refactored_score':61,'score_delta':5,'validation':{'status':'static_checks_failed','behavior_verified':False,'checks':[{'name':'Syntax','status':'pass','detail':'Compiled only'}]}}


class ExportTests(unittest.TestCase):
    def test_json_exact_payload(self):
        r=review(); self.assertEqual(json.loads(export_json(r))['result'],r)
    def test_distinct_reviews(self):
        self.assertNotEqual(json.loads(export_json(review(56)))['result'],json.loads(export_json(review(61)))['result'])
    def test_metadata(self):
        self.assertEqual(json.loads(export_json(review(),{'id':33}))['metadata']['id'],33)
    def test_version(self):
        self.assertEqual(json.loads(export_json(review()))['schema_version'],'1.0')
    def test_refactor_json(self):
        self.assertEqual(json.loads(export_json(assessment()))['result'],assessment())
    def test_invalid(self):
        for f in (export_json,export_markdown,export_pdf):
            with self.assertRaises(ValueError): f({'type':'error'})
    def test_missing_components(self):
        with self.assertRaises(ValueError): export_json({'type':'review'})
    def test_missing_validation(self):
        r=assessment(); del r['validation']
        with self.assertRaises(ValueError): export_json(r)
    def test_markdown_readable(self):
        text=export_markdown(review()).decode(); self.assertIn('Overall: 56',text); self.assertIn('Fix the input',text); self.assertNotIn('```json',text)
    def test_markdown_refactor(self):
        text=export_markdown(assessment()).decode(); self.assertIn('Score delta: 5',text); self.assertIn('Behavior preservation is not verified',text); self.assertIn('````',text)
    def test_pdf_header(self):
        self.assertTrue(export_pdf(review()).startswith(b'%PDF-'))
    def test_pdf_refactor(self):
        self.assertTrue(export_pdf(assessment()).endswith(b'%%EOF\n'))
    def test_pdf_long_code(self):
        r=assessment(); r['original_code']='    '+('x'*2000)+'\n'+('    print("<>&")\n'*300); self.assertTrue(export_pdf(r).startswith(b'%PDF-'))
    def test_unicode_json(self):
        r=review(); r['language_label']='日本語'; self.assertEqual(json.loads(export_json(r))['result'],r)
    def test_pdf_unicode(self):
        r=review(); r['language_label']='日本語'; self.assertTrue(export_pdf(r).startswith(b'%PDF-'))
    def test_endpoint(self):
        import importlib.util, sys
        from pathlib import Path
        from unittest.mock import Mock, patch
        if not all(importlib.util.find_spec(x) for x in ('flask','flask_cors')): self.skipTest('Flask or Flask-CORS unavailable')
        with patch.dict(sys.modules,{'mcp_client':Mock(),'tools.history':Mock()}),patch('atexit.register'):
            spec=importlib.util.spec_from_file_location('loop7_app',Path(__file__).resolve().parents[1]/'app.py'); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            client=mod.app.test_client()
            for fmt in ('json','markdown','pdf'):
                response=client.post('/export/'+fmt,json=assessment()); self.assertEqual(response.status_code,200); self.assertIn('attachment',response.headers['Content-Disposition'])
            self.assertEqual(client.post('/export/json',json={}).status_code,400)
            self.assertEqual(client.post('/export/unknown',json=review()).status_code,404)
            mod.get_review.return_value={'id':2,'created_at':'today','language':'python','score':56,'result':review()}
            self.assertEqual(json.loads(client.get('/export/json/2').data)['metadata']['id'],2)
