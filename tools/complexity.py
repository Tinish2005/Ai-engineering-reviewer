import ast

from .language_detector import detect_language
from .lang_java import analyze_java_complexity
from .lang_c_cpp import analyze_c_complexity


class _Complexity(ast.NodeVisitor):
    """Local structural estimate; nested executable scopes are measured separately."""
    def __init__(self):
        self.cyc = 1
        self.cog = 0
        self.depth = 0

    def nested(self, nodes):
        self.depth += 1
        try:
            for node in nodes:
                self.visit(node)
        finally:
            self.depth -= 1

    def visit_FunctionDef(self, node):
        # Definition bodies belong to their own scope. Defaults/decorators execute here.
        for expr in [*node.decorator_list, *node.args.defaults, *node.args.kw_defaults]:
            if expr is not None:
                self.visit(expr)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        for expr in [*node.decorator_list, *node.bases, *node.keywords]:
            self.visit(expr)

    def visit_Lambda(self, node):
        for expr in [*node.args.defaults, *node.args.kw_defaults]:
            if expr is not None:
                self.visit(expr)

    def visit_If(self, node):
        self._if(node, False)

    def _if(self, node, elif_branch):
        self.cyc += 1
        self.cog += 1 if elif_branch else 1 + self.depth
        self.visit(node.test)
        self.nested(node.body)
        if len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If) and node.orelse[0].col_offset == node.col_offset:
            self._if(node.orelse[0], True)
        elif node.orelse:
            self.cog += 1
            self.nested(node.orelse)

    def visit_For(self, node):
        self.cyc += 1
        self.cog += 1 + self.depth
        self.visit(node.target)
        self.visit(node.iter)
        self.nested(node.body)
        if node.orelse:
            self.cog += 1
            self.nested(node.orelse)

    visit_AsyncFor = visit_For

    def visit_While(self, node):
        self.cyc += 1
        self.cog += 1 + self.depth
        self.visit(node.test)
        self.nested(node.body)
        if node.orelse:
            self.cog += 1
            self.nested(node.orelse)

    def visit_ExceptHandler(self, node):
        self.cyc += 1
        self.cog += 1 + self.depth
        if node.type:
            self.visit(node.type)
        self.nested(node.body)

    def visit_IfExp(self, node):
        self.cyc += 1
        self.cog += 1 + self.depth
        self.visit(node.test)
        self.nested([node.body, node.orelse])

    def visit_BoolOp(self, node):
        self._bool(node, None)

    def _bool(self, node, parent_op):
        self.cyc += len(node.values) - 1
        op = type(node.op)
        self.cog += int(op != parent_op)
        for value in node.values:
            if isinstance(value, ast.BoolOp):
                self._bool(value, op)
            else:
                self.visit(value)

    def _comprehension(self, node):
        original_depth = self.depth
        try:
            for gen in node.generators:
                self.visit(gen.iter)
                self.cyc += 1
                self.cog += 1 + self.depth
                self.depth += 1
                self.visit(gen.target)
                for condition in gen.ifs:
                    self.cyc += 1
                    self.cog += 1 + self.depth
                    self.visit(condition)
            for expr in ([node.key, node.value] if isinstance(node, ast.DictComp) else [node.elt]):
                self.visit(expr)
        finally:
            self.depth = original_depth

    visit_ListComp = visit_SetComp = visit_DictComp = visit_GeneratorExp = _comprehension

    def visit_Match(self, node):
        self.cog += 1 + self.depth
        self.visit(node.subject)
        for case in node.cases:
            # An unguarded capture/wildcard is an unconditional default.
            default = isinstance(case.pattern, ast.MatchAs) and case.pattern.pattern is None
            if not default:
                self.cyc += 1
            if case.guard is not None:
                self.cyc += 1
                self.cog += 1 + self.depth + 1
                self.visit(case.guard)
            self.nested(case.body)


def _measure(nodes):
    visitor = _Complexity()
    for node in nodes:
        visitor.visit(node)
    return visitor.cyc, visitor.cog


def analyze_complexity(code: str, language: str = None) -> dict:
    """
    Compute complexity metrics.
    Python uses AST analysis; other languages use regex heuristics.
    """
    if language is None:
        language = detect_language(code)

    if language == "java":
        return analyze_java_complexity(code)
    if language in ("c", "cpp"):
        return analyze_c_complexity(code)

    # Python AST-based analysis
    findings = []
    functions = []

    try:
        tree = ast.parse(code)
        compile(tree, "<review-source>", "exec")  # Syntax validation only; never executed.
    except (SyntaxError, ValueError, TypeError, RecursionError, OverflowError) as e:
        return {
            "cyclomatic": {"per_function": [], "max": 0},
            "cognitive": {"per_function": [], "max": 0},
            "verdict": "unparseable",
            "findings": [{
                "title": "Code failed to parse",
                "category": "Complexity",
                "severity": "info",
                "location": {"line": getattr(e, "lineno", None) or 0},
                "reason": "Python source could not be parsed or compiled without execution.",
                "impact": "Complexity analysis is skipped when the code has syntax errors.",
                "recommendation": "Fix the syntax error and re-run the analysis.",
            }],
        }

    scopes = [(node.name, node.lineno, node.body)
              for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
    scopes.extend(("<lambda>", node.lineno, [node.body]) for node in ast.walk(tree) if isinstance(node, ast.Lambda))
    scopes.extend((f"<class {node.name}>", node.lineno, node.body) for node in ast.walk(tree) if isinstance(node, ast.ClassDef))
    module_cyc, module_cog = _measure(tree.body)
    if module_cyc > 1 or module_cog or (not scopes and tree.body):
        scopes.append(("<module>", 1, tree.body))
    for name, line, body in sorted(scopes, key=lambda scope: scope[1]):
        cyc, cog = _measure(body)
        functions.append({
            "name": name,
            "line": line,
            "cyclomatic": cyc,
            "cognitive": cog,
        })
        if cyc > 10:
            findings.append({
                "title": f"High cyclomatic complexity in {name}()",
                "category": "Complexity",
                "severity": "high" if cyc > 20 else "medium",
                "location": {"line": line},
                "reason": f"{name}() has cyclomatic complexity {cyc}.",
                "impact": "Functions above 10 are harder to reason about and test thoroughly.",
                "recommendation": "Extract helper functions, or split into smaller units of work.",
            })
        if cog > 15:
            findings.append({
                "title": f"High cognitive complexity in {name}()",
                "category": "Complexity",
                "severity": "high" if cog > 25 else "medium",
                "location": {"line": line},
                "reason": f"{name}() has cognitive complexity {cog}.",
                "impact": "Deeply nested logic is hard for humans to hold in mind while reading.",
                "recommendation": "Flatten nesting with early returns or extract nested blocks into helpers.",
            })

    max_cyc = max((f["cyclomatic"] for f in functions), default=0)
    max_cog = max((f["cognitive"] for f in functions), default=0)

    if max_cyc <= 5 and max_cog <= 8:
        verdict = "simple"
    elif max_cyc <= 10 and max_cog <= 15:
        verdict = "moderate"
    else:
        verdict = "complex"

    return {
        "cyclomatic": {
            "per_function": [{"name": f["name"], "line": f["line"], "value": f["cyclomatic"]} for f in functions],
            "max": max_cyc,
        },
        "cognitive": {
            "per_function": [{"name": f["name"], "line": f["line"], "value": f["cognitive"]} for f in functions],
            "max": max_cog,
        },
        "verdict": verdict,
        "findings": findings,
        "note": "Python AST structural estimates; module, class, and lambda scopes included. Cognitive metric is project-specific.",
    }
