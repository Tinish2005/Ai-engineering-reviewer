"""Lightweight lexical masking, not a C-family parser."""
import re
_TOKEN = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\[\s\S]|[^"\\])*"|\'(?:\\[\s\S]|[^\'\\])*\'')
def mask(code, literals=True):
    def replace(m):
        if not literals and m.group()[0] in ('"', "'"):
            return m.group()
        return ''.join('\n' if c == '\n' else ' ' for c in m.group())
    return _TOKEN.sub(replace, code)

def complexity(code):
    clean = mask(code)
    # File-level approximation: count decisions and boolean operators; ignore class/function braces.
    decision = re.compile(r'\b(?:if|for|while|case|catch)\b|&&|\|\||\?')
    tokens = re.compile(r'\belse\s+if\b|\b(?:if|for|while|case|catch)\b|&&|\|\||\?|[{};]')
    stack = []; pending = False; cognitive = 0
    for match in tokens.finditer(clean):
        token = match.group()
        if token == '{':
            stack.append(pending); pending = False
        elif token == '}':
            if stack: stack.pop()
            pending = False
        elif token == ';': pending = False
        elif token in ('&&', '||'):
            cognitive += 1
        else:
            cognitive += 1 + sum(stack)
            pending = True
    cyc = 1 + len(decision.findall(clean))
    return {'cyclomatic': {'per_function': [], 'max': cyc}, 'cognitive': {'per_function': [], 'max': cognitive},
            'verdict': 'simple' if cyc <= 5 and cognitive <= 8 else 'moderate' if cyc <= 15 and cognitive <= 20 else 'complex',
            'findings': [], 'note': 'File-level lexical estimate, not per-function metrics; unsupported complexity rules are not checked.'}
