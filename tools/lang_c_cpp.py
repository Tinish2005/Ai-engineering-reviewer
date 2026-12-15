import re
from .c_family_lex import mask


def analyze_c_metrics(code: str, is_cpp: bool = False) -> dict:
    lines = code.splitlines()
    total = len(lines)
    blank = sum(1 for line in lines if not line.strip())
    # C/C++ single-line comment '//'
    comment = sum(1 for line in lines if line.strip().startswith("//") or line.strip().startswith("*"))
    code_lines = total - blank - comment

    # Very rough function detector: `return_type name(...)` on a single line followed by `{`
    function_pattern = r"\b\w[\w\s\*]*\s+(\w+)\s*\([^\)]*\)\s*\{"
    clean = mask(code)
    function_count = len(re.findall(function_pattern, clean))

    # C++ class detection
    class_count = 0
    if is_cpp:
        class_count = len(re.findall(r"\bclass\s+\w+", clean))
        class_count += len(re.findall(r"\bstruct\s+\w+", clean))

    comment_ratio = round((comment / total) * 100, 1) if total else 0.0

    return {
        "total_lines": total,
        "code_lines": code_lines,
        "comment_lines": comment,
        "blank_lines": blank,
        "function_count": function_count,
        "class_count": class_count,
        "comment_ratio_pct": comment_ratio,
    }


def analyze_c_complexity(code: str) -> dict:
    from .c_family_lex import complexity
    return complexity(code)


def check_c_cpp_security(code: str) -> list:
    findings = []
    patterns = [
        {
            "pattern": r"\bgets\s*\(",
            "title": "Use of gets()",
            "severity": "critical",
            "reason": "gets() reads unlimited input into a buffer with no bounds check.",
            "impact": "Classic buffer overflow. Never safe.",
            "recommendation": "Use fgets() with a size limit instead.",
        },
        {
            "pattern": r"\bstrcpy\s*\(",
            "title": "Use of strcpy()",
            "severity": "high",
            "reason": "strcpy() performs no bounds checking on the destination buffer.",
            "impact": "Can cause buffer overflows if source is longer than destination.",
            "recommendation": "Use strncpy() or strlcpy() with an explicit size limit.",
        },
        {
            "pattern": r"\bstrcat\s*\(",
            "title": "Use of strcat()",
            "severity": "high",
            "reason": "strcat() performs no bounds checking on the destination.",
            "impact": "Can cause buffer overflows.",
            "recommendation": "Use strncat() or strlcat() with an explicit size limit.",
        },
        {
            "pattern": r"\bsprintf\s*\(",
            "title": "Use of sprintf()",
            "severity": "high",
            "reason": "sprintf() writes to a buffer with no size limit.",
            "impact": "Can cause buffer overflows if formatted output exceeds buffer size.",
            "recommendation": "Use snprintf() with an explicit size limit.",
        },
        {
            "pattern": r"\bsystem\s*\(",
            "title": "Use of system()",
            "severity": "high",
            "reason": "system() invokes a shell to run the command.",
            "impact": "Enables command injection if the argument comes from untrusted input.",
            "recommendation": "Use exec-family functions with argument arrays and no shell.",
        },
        {
            "pattern": r"\bscanf\s*\(\s*\"[^\"]*%s",
            "title": "scanf() with unbounded %s",
            "severity": "high",
            "reason": "scanf(\"%s\", ...) has no length limit on the input.",
            "impact": "Buffer overflow.",
            "recommendation": "Specify a maximum field width: scanf(\"%99s\", buf).",
        },
    ]

    from .c_family_lex import mask
    lines = mask(code, literals=False).splitlines()
    executable = mask(code).splitlines()
    for entry in patterns:
        for i, line in enumerate(lines, start=1):
            if any(executable[i-1][m.start():m.start()+1].strip() for m in re.finditer(entry["pattern"], line)):
                findings.append({
                    "title": entry["title"],
                    "category": "Security",
                    "severity": entry["severity"],
                    "location": {"line": i},
                    "reason": entry["reason"],
                    "impact": entry["impact"],
                    "recommendation": entry["recommendation"],
                })
    for i, line in enumerate(executable, 1):
        if re.search(r'(^|[;{}])\s*(?:std::)?scanf\s*\(', line):
            findings.append({'title':'Unchecked scanf() result', 'category':'Security', 'severity':'medium', 'location':{'line':i}, 'reason':'A standalone scanf call discards its return value.', 'impact':'Failed input may leave destination data uninitialized.', 'recommendation':'Check the number of successfully assigned items before using the destination.'})
    return findings


def analyze_c_maintainability(code: str) -> dict:
    findings = []
    lines = code.splitlines()

    LONG_LINE = 120
    for i, line in enumerate(lines, start=1):
        if len(line) > LONG_LINE:
            findings.append({
                "title": "Line exceeds recommended length",
                "category": "Maintainability",
                "severity": "low",
                "location": {"line": i},
                "reason": f"Line {i} is {len(line)} characters long (limit {LONG_LINE}).",
                "impact": "Long lines are harder to read and review.",
                "recommendation": f"Wrap the line to stay under {LONG_LINE} characters.",
            })
        s = line.strip()
        if "TODO" in s or "FIXME" in s:
            findings.append({
                "title": "Unresolved TODO/FIXME",
                "category": "Maintainability",
                "severity": "low",
                "location": {"line": i},
                "reason": f"Line {i} contains a TODO or FIXME marker.",
                "impact": "Unresolved markers indicate incomplete work.",
                "recommendation": "Track the item and remove the marker once addressed.",
            })

    return {
        "docstring_coverage_pct": None,
        "findings": findings,
        "note": "C/C++ maintainability uses regex heuristics (docstring coverage not applicable).",
    }