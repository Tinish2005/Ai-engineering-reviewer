"""Conservative static checks for generated code. Never execute submitted code."""
import ast
from collections import Counter


def _component(review, kind, title=None):
    if not isinstance(review, dict) or review.get('type') != 'review':
        raise ValueError('Invalid review response')
    matches = [c for c in review.get('components', []) if c.get('type') == kind and (title is None or c.get('title') == title)]
    if len(matches) != 1:
        raise ValueError('Missing or ambiguous review component: ' + kind)
    return matches[0]


def _score(review):
    card = _component(review, 'score_card')
    value = card.get('overall')
    if type(value) is not int or not 0 <= value <= 100 or not card.get('scoring_version'):
        raise ValueError('Invalid engineering score')
    return card


def _interfaces(tree):
    result = {}
    def visit(body, prefix=''):
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not node.name.startswith('_') or node.name.startswith('__'):
                    result[prefix + node.name] = (type(node).__name__, ast.dump(node.args), ast.dump(node.returns) if node.returns else None, tuple(ast.dump(d) for d in node.decorator_list))
            elif isinstance(node, ast.ClassDef) and not node.name.startswith('_'):
                result[prefix + node.name] = ('class', tuple(ast.dump(b) for b in node.bases), tuple(ast.dump(k) for k in node.keywords), tuple(ast.dump(d) for d in node.decorator_list))
                visit(node.body, prefix + node.name + '.')
    visit(tree.body)
    return result


def _security(review):
    findings = _component(review, 'finding_list', 'Security').get('findings')
    if not isinstance(findings, list):
        raise ValueError('Invalid security findings')
    return Counter((f['title'], f['severity']) for f in findings)


def validate_refactor(original, candidate, before, after):
    """Return explicit evidence and limitations; static checks never prove behavior."""
    checks = []
    def check(name, status, detail):
        checks.append(dict(name=name, status=status, detail=detail))
    a, b = _score(before), _score(after)
    delta = b['overall'] - a['overall']
    lang = before.get('language')
    same_language = lang == after.get('language') and lang in {'python', 'java', 'c', 'cpp'}
    check('Language consistency', 'pass' if same_language else 'fail', 'Both reviews must identify the same supported language.')
    check('Scoring consistency', 'pass' if a['scoring_version'] == b['scoring_version'] else 'fail', 'Both scores must use the same rubric.')
    unchanged = original.strip() == candidate.strip()
    clean_unchanged = unchanged and same_language and ((a['overall'] == 100 and b['overall'] == 100) or (lang != 'python' and a.get('weighted_score') == 100 and b.get('weighted_score') == 100 and a['overall'] == b['overall']))
    check('Code changed', 'not_checked' if clean_unchanged else 'pass' if not unchanged else 'fail', 'Whitespace-only surrounding changes do not qualify.')
    if lang == 'python' and same_language:
        try:
            old = ast.parse(original); new = ast.parse(candidate)
            compile(old, '<original>', 'exec'); compile(new, '<candidate>', 'exec')
        except (SyntaxError, ValueError, TypeError, RecursionError, OverflowError):
            check('Python syntax', 'fail', 'Original or candidate cannot be compiled without execution.')
            check('Public callable interface', 'not_checked', 'Syntax must be valid first.')
        else:
            check('Python syntax', 'pass', 'Both snippets compile; neither was executed.')
            old_api, new_api = _interfaces(old), _interfaces(new)
            changed = sorted(k for k, v in old_api.items() if new_api.get(k) != v)
            check('Public callable interface', 'fail' if changed else 'pass', 'Removed or changed: ' + ', '.join(changed) if changed else 'Existing top-level public functions/classes and declared methods retained with matching signatures.')
    else:
        check('Syntax', 'not_checked', 'No compiler validation configured for this language.')
        check('Public callable interface', 'not_checked', 'Python-only interface check.')
    old_sec, new_sec = _security(before), _security(after)
    introduced = new_sec - old_sec
    check('New security findings', 'fail' if introduced else 'pass', f'{sum(introduced.values())} new finding(s) by title and severity.')
    serious = sum(n for (_, severity), n in new_sec.items() if severity in {'critical', 'high'})
    incomplete = any('incomplete' in title.lower() for title, _ in new_sec)
    check('Remaining serious security findings', 'fail' if serious or incomplete else 'pass', f'{serious} high/critical finding(s); analysis incomplete: {incomplete}.')
    check('Score improvement', 'not_checked' if clean_unchanged else 'pass' if delta > 0 else 'fail', f'Score difference: {delta:+d}.')
    check('Behavior preservation', 'not_checked', 'No submitted code executed; semantic equivalence is unproven.')
    if lang == 'python' and same_language and not unchanged:
        try:
            def calls(source):
                from .security import _Scanner, _name
                tree = ast.parse(source)
                names = Counter()
                class Scanner(_Scanner):
                    def visit_Call(self, node):
                        name = _name(node.func, self.scope)
                        if name == 'os.system' or (name and name.startswith(('subprocess.', 'pickle.'))):
                            names[name] += 1
                        ast.NodeVisitor.generic_visit(self, node)
                Scanner(tree).visit(tree)
                return names
            removed = calls(original) - calls(candidate)
            if removed:
                check('Potential behavior change', 'fail', 'External command or serialization calls removed/replaced: ' + ', '.join(removed) + '. Human review required.')
        except (SyntaxError, ValueError, RecursionError):
            pass
    if lang in ('java', 'c', 'cpp') and same_language and not unchanged:
        import re
        from .c_family_lex import mask
        pattern = r'\bRuntime\s*\.\s*getRuntime\s*\(\s*\)\s*\.\s*exec\s*\(' if lang == 'java' else r'\bsystem\s*\('
        if len(re.findall(pattern, mask(original))) > len(re.findall(pattern, mask(candidate))):
            check('Potential behavior change', 'fail', 'External command execution removed or replaced. Review the intended command behavior and authorization requirements.')
    if lang in ('c', 'cpp') and same_language and not unchanged:
        import re
        from .c_family_lex import mask
        old_text, new_text = mask(original), mask(candidate)
        if re.search(r'\bstrcpy\s*\(', old_text) and re.search(r'\bstrncpy\s*\(', new_text):
            check('Potential input truncation', 'not_checked', 'Bounded copying may truncate long input; review the intended behavior and error handling.')
        if re.search(r'\bscanf\s*\(\s*"[^"\n]*%s', mask(original, literals=False)) and re.search(r'\bscanf\s*\(\s*"[^"\n]*%\d+s', mask(candidate, literals=False)):
            check('Potential input handling change', 'not_checked', 'A scanf field width was introduced; long input may be left unread. Review input semantics.')
    if any(c['status'] == 'fail' for c in checks):
        status = 'static_checks_failed'
    elif clean_unchanged:
        status = 'no_changes'
    elif lang != 'python':
        status = 'partial_static_checks'
    else:
        status = 'static_checks_passed'
    return {'status': status, 'checks': checks, 'behavior_verified': False, 'original_score': a['overall'], 'refactored_score': b['overall'], 'score_delta': delta}
