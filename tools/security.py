"""Static security checks. Submitted code is parsed, never executed."""
import ast
import re

from .language_detector import detect_language
from .lang_java import check_java_security
from .lang_c_cpp import check_c_cpp_security


class _Scope(ast.NodeVisitor):
    """Conservative lexical bindings; ambiguous/reassigned names are not resolved."""
    def __init__(self, parent=None):
        self.parent = parent
        self.bindings = {}

    def bind(self, name, value=None):
        self.bindings[name] = value if name not in self.bindings else None

    def resolve(self, name):
        if name in self.bindings:
            return self.bindings[name]
        if self.parent:
            return self.parent.resolve(name)
        return 'builtins.' + name if name in ('eval', 'exec') else None

    def visit_Import(self, node):
        for a in node.names:
            self.bind(a.asname or a.name.split('.')[0], a.name if a.asname else a.name.split('.')[0])

    def visit_ImportFrom(self, node):
        for a in node.names:
            self.bind(a.asname or a.name, f'{node.module}.{a.name}' if not node.level and node.module and a.name != '*' else None)

    def visit_Name(self, node):
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            self.bind(node.id)

    def visit_Assign(self, node):
        # Resolve simple aliases only; reassignment invalidates the binding.
        value = _name(node.value, self)
        for target in node.targets:
            if isinstance(target, ast.Name):
                self.bind(target.id, value)
            else:
                self.visit(target)
        self.visit(node.value)

    def visit_FunctionDef(self, node):
        self.bind(node.name)

    visit_AsyncFunctionDef = visit_FunctionDef
    visit_ClassDef = visit_FunctionDef

    def visit_Lambda(self, node):
        pass

    def visit_ExceptHandler(self, node):
        if node.name:
            self.bind(node.name)
        self.generic_visit(node)

    def visit_Global(self, node):
        for name in node.names:
            self.bind(name)

    visit_Nonlocal = visit_Global


def _name(node, scope):
    if isinstance(node, ast.Name):
        return scope.resolve(node.id)
    if isinstance(node, ast.Attribute):
        base = _name(node.value, scope)
        return f'{base}.{node.attr}' if base else None
    return None


def _literal(node):
    return isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes))


def _credential_name(name):
    name = re.sub(r'([a-z0-9])([A-Z])', r'\1_\2', name).lower()
    return bool(re.search(r'(?:^|_)(?:password|passwd|pwd|secret|api_key|access_token|auth_token|private_key|client_secret)(?:_|$)', name))


class _Scanner(ast.NodeVisitor):
    def __init__(self, tree):
        self.scope = _Scope()
        self.scope.visit(tree)
        self.findings = []
        self._reported_env_fallbacks = set()

    def add(self, node, title, severity, reason, impact, recommendation):
        self.findings.append(dict(title=title, category='Security', severity=severity,
                                  location={'line': node.lineno}, reason=reason,
                                  impact=impact, recommendation=recommendation))

    def _body(self, node):
        previous = self.scope
        self.scope = _Scope(previous)
        if hasattr(node, 'args'):
            args = node.args
            for arg in args.posonlyargs + args.args + args.kwonlyargs + [a for a in (args.vararg, args.kwarg) if a]:
                self.scope.bind(arg.arg)
        body = node.body if isinstance(node.body, list) else [node.body]
        for part in body:
            self.scope.visit(part)
        for part in body:
            self.visit(part)
        self.scope = previous

    def visit_FunctionDef(self, node):
        for part in node.decorator_list + node.args.defaults + [v for v in node.args.kw_defaults if v is not None]:
            self.visit(part)
        self._body(node)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        for part in node.decorator_list + node.bases + node.keywords:
            self.visit(part)
        self._body(node)

    def visit_Lambda(self, node):
        for part in node.args.defaults + [v for v in node.args.kw_defaults if v is not None]:
            self.visit(part)
        self._body(node)

    def visit_Call(self, node):
        name = _name(node.func, self.scope)
        self._env_fallback(node)
        arg = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg in ('args', 'source', 'command')), None)
        if name in ('builtins.eval', 'builtins.exec'):
            call = name.split('.')[-1]
            fixed = _literal(arg)
            self.add(node, f'Use of {call}()', 'medium' if fixed else 'critical',
                     'Dynamic code execution with a fixed literal.' if fixed else 'Dynamic code execution with a nonliteral or unknown input.',
                     'Unnecessary risky API; this does not establish external control.' if fixed else 'May execute arbitrary code if input is untrusted; data flow is not verified.',
                     'Replace with ordinary Python expressions or explicit dispatch; use ast.literal_eval only for literal data.')
        elif name in ('pickle.load', 'pickle.loads', '_pickle.load', '_pickle.loads'):
            self.add(node, f'Use of {name}()', 'critical', 'Pickle can execute code during deserialization.',
                     'Untrusted serialized data can trigger code execution; trust is not established.', 'Use JSON for untrusted data; only deserialize trusted pickle data.')
        elif name == 'os.system':
            self.add(node, 'Use of os.system()', 'medium' if _literal(arg) else 'high', 'Command executes through a shell.',
                     'Fixed shell command is a risky practice.' if _literal(arg) else 'Potential shell injection if the command is externally controlled.',
                     'Use a fixed executable with validated arguments and shell=False; do not accept arbitrary command strings.')
        elif name in {'subprocess.' + method for method in ('run', 'Popen', 'call', 'check_call', 'check_output', 'getoutput', 'getstatusoutput')}:
            shell = next((k.value for k in node.keywords if k.arg == 'shell'), None)
            shell_on = name in ('subprocess.getoutput', 'subprocess.getstatusoutput') or (isinstance(shell, ast.Constant) and bool(shell.value))
            if shell_on:
                self.add(node, 'Subprocess uses a shell', 'medium' if _literal(arg) else 'high', 'The subprocess invokes a shell.',
                         'Shell injection is possible with untrusted command input.', 'Use a fixed executable and validated argument list with shell=False.')
            elif shell is not None and not isinstance(shell, ast.Constant):
                self.add(node, 'Dynamic subprocess shell setting', 'medium', 'Shell mode cannot be determined statically.', 'Shell execution may be enabled at runtime.', 'Set shell=False explicitly and validate arguments.')
            # A fixed executable is different from a caller-selected executable.
            if not shell_on and not (_literal(arg) or (isinstance(arg, (ast.List, ast.Tuple)) and arg.elts and _literal(arg.elts[0]))):
                self.add(node, 'Potential arbitrary subprocess command', 'high', 'The executable is not a statically fixed string.', 'An untrusted caller may select an executable even with shell=False; data flow is not verified.', 'Use an allowlist of fixed executables and validate arguments.')
        if isinstance(node.func, ast.Attribute) and node.func.attr in ('execute', 'executemany') and node.args:
            query = node.args[0]
            if isinstance(query, (ast.BinOp, ast.JoinedStr)):
                literals = ' '.join(n.value for n in ast.walk(query) if isinstance(n, ast.Constant) and isinstance(n.value, str))
                if re.search(r'\b(?:SELECT|INSERT|UPDATE|DELETE|DROP|ALTER)\b', literals, re.I) and any(isinstance(n, ast.Name) for n in ast.walk(query)):
                    self.add(node, 'Potential SQL injection', 'high', 'SQL-like query is dynamically constructed.', 'Untrusted input may alter the query; data flow is unverified.', 'Use parameterized queries rather than string interpolation.')
        self.generic_visit(node)

    def visit_Dict(self, node):
        for key, value in zip(node.keys, node.values):
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                self._credential(ast.copy_location(ast.Name(id=key.value), key), value)
        self.generic_visit(node)

    def _env_fallback(self, node, target_name=''):
        """Flag literal defaults only for resolved environment lookups of credentials."""
        if not isinstance(node, ast.Call) or id(node) in self._reported_env_fallbacks:
            return
        if _name(node.func, self.scope) not in ('os.getenv', 'os.getenvb', 'os.environ.get', 'os.environb.get'):
            return
        key = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == 'key'), None)
        default = node.args[1] if len(node.args) > 1 else next((k.value for k in node.keywords if k.arg == 'default'), None)
        key_name = ''
        if _literal(key):
            key_name = key.value.decode('ascii', errors='ignore') if isinstance(key.value, bytes) else key.value
        if not (_credential_name(target_name) or _credential_name(key_name)):
            return
        if _literal(default) and default.value.strip():
            self._reported_env_fallbacks.add(id(node))
            self.add(node, 'Potential hardcoded fallback credential', 'high',
                     'A credential environment lookup has a nonempty string or bytes default.',
                     'The embedded credential may be used when the environment variable is missing.',
                     'Require the credential from the environment or a secret manager without a literal fallback; rotate exposed real credentials.')

    def _credential(self, target, value):
        name = target.id if isinstance(target, ast.Name) else target.attr if isinstance(target, ast.Attribute) else ''
        if _credential_name(name) and _literal(value) and value.value.strip():
            self.add(target, 'Potential hardcoded credential', 'high', 'A credential-like variable is assigned a nonempty string literal.', 'If genuine, credentials may be exposed in source control or reports.', 'Load credentials from environment variables or a secret manager; rotate exposed real credentials.')
        self._env_fallback(value, name)

    def visit_Assign(self, node):
        for target in node.targets:
            self._credential(target, node.value)
        self.generic_visit(node)

    def visit_AnnAssign(self, node):
        self._credential(node.target, node.value)
        self.generic_visit(node)


def check_security(code: str, language: str = None) -> list:
    """Preserve the original MCP finding-list contract and language dispatch."""
    language = language or detect_language(code)
    if language == 'java':
        return check_java_security(code)
    if language in ('c', 'cpp'):
        return check_c_cpp_security(code)
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError) as exc:
        return [{'title': 'Python security analysis incomplete', 'category': 'Security', 'severity': 'info',
                 'location': {'line': getattr(exc, 'lineno', None) or 1},
                 'reason': 'Source could not be parsed as Python.', 'impact': 'Security findings could not be evaluated; absence of findings does not mean safe code.',
                 'recommendation': 'Check syntax and language selection, then review again.'}]
    scanner = _Scanner(tree)
    scanner.visit(tree)
    return sorted(scanner.findings, key=lambda f: f['location']['line'])
