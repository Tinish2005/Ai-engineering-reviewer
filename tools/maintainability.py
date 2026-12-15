"""Best-effort static maintainability checks; never execute submitted code."""
import ast
import io
import re
import tokenize
from collections import Counter

from .language_detector import detect_language
from .lang_java import analyze_java_maintainability
from .lang_c_cpp import analyze_c_maintainability

LONG_LINE_LIMIT = 120
LONG_FUNCTION_LINES = 40
TOO_MANY_PARAMS = 5
DUPLICATE_MIN_LENGTH = 30
_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
_SCOPES = _FUNCTIONS + (ast.ClassDef, ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
_DYNAMIC = {'locals', 'globals', 'vars', 'eval', 'exec'}


def _finding(title, severity, line, reason, impact, recommendation):
    return dict(title=title, category='Maintainability', severity=severity,
                location={'line': line}, reason=reason, impact=impact,
                recommendation=recommendation)


def _scope_nodes(body):
    """Walk immediate lexical scope, without descending into nested scopes."""
    stack = list(reversed(body))
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, _SCOPES):
            stack.extend(reversed(list(ast.iter_child_nodes(node))))


def _name_loads(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}


def _dynamic(node):
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _DYNAMIC
               for n in ast.walk(node))


def _local_checks(func, add):
    nodes = list(_scope_nodes(func.body))
    loads = _name_loads(func)  # conservative: include closures and comprehensions
    external = {name for n in nodes if isinstance(n, (ast.Global, ast.Nonlocal)) for name in n.names}
    params = {a.arg for a in ast.walk(func.args) if isinstance(a, ast.arg)}
    stores = {}
    for n in nodes:
        if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    stores.setdefault(target.id, target.lineno)
    if not _dynamic(func):
        for name, line in stores.items():
            if name not in loads | external | params and not name.startswith('_'):
                add(f'Possibly unused local variable: {name}', 'low', line,
                    'A local assignment has no visible read in this function or its nested scopes.',
                    'Unused bindings obscure intent.', 'Remove the binding if unnecessary; preserve any required side effects.')
    if not _dynamic(func):
        # Heuristic: callbacks, overrides and API contracts can intentionally accept unused arguments.
        if not func.decorator_list:
            for arg in func.args.posonlyargs + func.args.args + func.args.kwonlyargs:
                if arg.arg not in loads and arg.arg not in ('self', 'cls') and not arg.arg.startswith('_'):
                    add(f'Possibly unused parameter: {arg.arg}', 'low', arg.lineno,
                        'No visible read of this parameter in the function.', 'May indicate missing behavior or an intentional API contract.', 'Review intent; preserve public signatures when required.')
        for n in nodes:
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                for alias in n.names:
                    name = alias.asname or alias.name.split('.')[0]
                    if name not in loads and name != '*' and not name.startswith('_') and alias.asname != alias.name:
                        add(f'Possibly unused import: {name}', 'low', n.lineno, 'Local import has no visible reference.', 'Unnecessary imports add dependency noise.', 'Remove only if side effects are not needed.')
    # Only report explicit manual open/close pairs; ownership of other handles is unknown.
    # A locally shadowed open is not necessarily the built-in.
    shadowed = 'open' in params | set(stores) | external or any(
        isinstance(n, (ast.Import, ast.ImportFrom)) and any((a.asname or a.name.split('.')[0]) == 'open' for a in n.names)
        or isinstance(n, _FUNCTIONS) and n.name == 'open' for n in nodes)
    if not shadowed:
        for n in nodes:
            if not isinstance(n, ast.Assign) or len(n.targets) != 1 or not isinstance(n.targets[0], ast.Name):
                continue
            if not isinstance(n.value, ast.Call) or not isinstance(n.value.func, ast.Name) or n.value.func.id != 'open':
                continue
            name = n.targets[0].id
            closes = [c for c in nodes if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                      and c.func.attr == 'close' and isinstance(c.func.value, ast.Name)
                      and c.func.value.id == name and c.lineno > n.lineno]
            # Report handles read locally without explicit cleanup; skip possible ownership transfer.
            direct_reads = any(isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and isinstance(c.func.value, ast.Name) and c.func.value.id == name and c.func.attr in ('read', 'readline', 'readlines', 'write', 'writelines') for c in nodes)
            escapes = any((isinstance(c, ast.Return) and isinstance(c.value, ast.Name) and c.value.id == name) or (isinstance(c, ast.Call) and any(isinstance(a, ast.Name) and a.id == name for a in c.args)) for c in nodes)
            if closes or (direct_reads and not escapes):
                add('Manual file resource management', 'low', n.lineno,
                    'A file is opened and managed outside a with statement; cleanup may be missing or incomplete.',
                    'Manual cleanup is easier to get wrong on exceptional paths.',
                    'Prefer with open(...) when ownership and lifetime permit; preserve cleanup semantics.')


def analyze_maintainability(code: str, language: str = None) -> dict:
    if language is None:
        language = detect_language(code)
    if language == 'java':
        return analyze_java_maintainability(code)
    if language in ('c', 'cpp'):
        return analyze_c_maintainability(code)
    findings = []
    def add(*args):
        findings.append(_finding(*args))
    lines = code.splitlines()
    for i, line in enumerate(lines, 1):
        if len(line) > LONG_LINE_LIMIT:
            add('Line exceeds recommended length', 'low', i,
                f'Line {i} is {len(line)} characters long (limit {LONG_LINE_LIMIT}).',
                'Long lines are harder to review.', 'Wrap the expression where practical.')
    try:
        for token in tokenize.generate_tokens(io.StringIO(code).readline):
            if token.type == tokenize.COMMENT and re.search(r'\b(?:TODO|FIXME)\b', token.string):
                add('Unresolved TODO/FIXME', 'low', token.start[0], 'A comment contains a TODO or FIXME marker.',
                    'Incomplete work may be overlooked.', 'Track the item and remove the marker once addressed.')
    except (tokenize.TokenError, SyntaxError):
        pass
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError):
        add('Python maintainability analysis incomplete', 'info', 1, 'Source could not be parsed as Python.',
            'Structural checks and documentation coverage are unavailable.', 'Correct the syntax and review again.')
        return {'docstring_coverage_pct': None, 'findings': findings}
    functions = [n for n in ast.walk(tree) if isinstance(n, _FUNCTIONS)]
    documented = 0
    for node in functions:
        length = node.end_lineno - node.lineno + 1
        if length > LONG_FUNCTION_LINES:
            add(f'Long function: {node.name}()', 'medium', node.lineno,
                f'Function spans {length} lines (soft limit {LONG_FUNCTION_LINES}).',
                'Long functions are harder to test.', 'Extract cohesive helper functions.')
        args = node.args
        count = len(args.posonlyargs) + len(args.args) + len(args.kwonlyargs) + bool(args.vararg) + bool(args.kwarg)
        if count > TOO_MANY_PARAMS:
            add(f'Too many parameters in {node.name}()', 'medium', node.lineno,
                f'Function declares {count} parameters (soft limit {TOO_MANY_PARAMS}).',
                'Long parameter lists are harder to use.', 'Group related parameters where appropriate.')
        if ast.get_docstring(node):
            documented += 1
        else:
            add(f'Missing docstring in {node.name}()', 'low', node.lineno,
                'Function has no docstring.', 'Intent and interface may be unclear.', 'Document purpose, inputs and return value.')
        _local_checks(node, add)
    for n in ast.walk(tree):
        if isinstance(n, ast.ExceptHandler):
            bare = n.type is None
            silent = bool(n.body) and all(isinstance(s, ast.Pass) or isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and s.value.value is Ellipsis for s in n.body)
            if bare or silent:
                # One finding per handler, avoiding double penalties for bare+silent.
                title = 'Bare except with silent failure' if bare and silent else 'Bare except' if bare else 'Silent exception handling'
                add(title, 'medium', n.lineno,
                    'Handler catches all exceptions.' if bare and not silent else 'Handler discards exceptions without reporting or recovery.' if not bare else 'Handler catches all exceptions and silently discards them.',
                    'Failures can be hidden or unexpected exceptions swallowed.', 'Catch specific expected exceptions and handle, report or re-raise them as appropriate.')
    # Module imports only; AST name loads avoid substring/comment false negatives.
    # Public reexports may be intentional, so skip explicit aliases of the same name and __all__ modules.
    loads = _name_loads(tree)
    exported = any(isinstance(n, ast.Name) and n.id == '__all__' for n in ast.walk(tree))
    if not exported and not _dynamic(tree):
        for n in tree.body:
            if isinstance(n, (ast.Import, ast.ImportFrom)) and not (isinstance(n, ast.ImportFrom) and n.module == '__future__'):
                for alias in n.names:
                    name = alias.asname or alias.name.split('.')[0]
                    if name == '*' or name.startswith('_') or alias.asname == alias.name or name in loads:
                        continue
                    add(f'Possibly unused import: {name}', 'low', n.lineno,
                        'Imported name has no visible AST reference in this snippet.',
                        'Unnecessary imports add dependency noise.', 'Remove only if not needed for side effects or external consumers.')
    # Repeated executable statements, not comments, docstrings or raw secret values.
    candidates = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Expr)) and n.lineno == n.end_lineno:
            if isinstance(n, ast.Expr) and not isinstance(n.value, ast.Call):
                continue
            if len(lines[n.lineno - 1].strip()) >= DUPLICATE_MIN_LENGTH:
                candidates.append((ast.dump(n, include_attributes=False), n.lineno))
    counts = Counter(key for key, _ in candidates)
    seen = set()
    for key, line in sorted(candidates, key=lambda item: item[1]):
        if counts[key] >= 3 and key not in seen:
            seen.add(key)
            add('Repeated statement detected', 'low', line, f'Equivalent statement appears {counts[key]} times.',
                'Repeated logic may require coordinated changes.', 'Consider a shared helper if repetition is not intentional.')
    findings.sort(key=lambda f: (f['location']['line'], f['title']))
    return {'docstring_coverage_pct': round(documented / len(functions) * 100, 1) if functions else None,
            'findings': findings}
