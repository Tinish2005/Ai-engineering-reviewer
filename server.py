import json
from trace_support import trace_tool
from mcp.server.fastmcp import FastMCP
from tools import (
    analyze_metrics,
    analyze_complexity,
    check_security,
    analyze_maintainability,
    check_company_rules as _check_company_rules,
    compute_engineering_score,
    detect_language,
    language_label,
)
from core import run_review
from ai_layer import generate_review_reasoning, generate_fixed_code, GenerationUnavailable, QuotaExhausted

mcp = FastMCP("AI Engineering Reviewer")

@mcp.tool()
def detect_code_language(code: str) -> dict:
    """Detect the programming language of a code snippet. Returns language code and label."""
    lang = detect_language(code)
    return {"language": lang, "label": language_label(lang)}
    
@mcp.tool()
def get_metrics(code: str) -> dict:
    """Compute size and structure metrics for the given code."""
    return analyze_metrics(code)


@mcp.tool()
def get_complexity(code: str) -> dict:
    """Compute cyclomatic and cognitive complexity per function."""
    return analyze_complexity(code)


@mcp.tool()
def get_security(code: str) -> list:
    """Detect risky security patterns."""
    return check_security(code)


@mcp.tool()
def get_maintainability(code: str) -> dict:
    """Analyze maintainability issues."""
    return analyze_maintainability(code)


@mcp.tool()
def check_company_rules(code: str) -> dict:
    """Check code against company rules from rules.yaml."""
    review_data = {
        "metrics": analyze_metrics(code),
        "complexity": analyze_complexity(code),
        "security": check_security(code),
        "maintainability": analyze_maintainability(code),
        "language": detect_language(code),
    }
    return _check_company_rules(code, review_data)


@mcp.tool()
def get_engineering_score(code: str) -> dict:
    """Compute an overall engineering score (0-100) with per-category breakdown."""
    review_data = {
        "metrics": analyze_metrics(code),
        "complexity": analyze_complexity(code),
        "security": check_security(code),
        "maintainability": analyze_maintainability(code),
        "language": detect_language(code),
    }
    rule_check = _check_company_rules(code, review_data)
    return compute_engineering_score(review_data, rule_check)


@mcp.tool()
@trace_tool(mcp, "get_ai_reasoning")
def get_ai_reasoning(review_data: str) -> dict:
    """Use Gemini to reason over deterministic findings."""
    try:
        data = json.loads(review_data)
    except Exception:
        return {"summary": "Invalid JSON.", "priority_issues": [], "suggestions": []}
    return generate_review_reasoning(data)


@mcp.tool()
@trace_tool(mcp, "full_review")
def full_review(code: str) -> dict:
    """Run the full engineering review pipeline."""
    return run_review(code)


@mcp.tool()
@trace_tool(mcp, "generate_refactored_code")
def generate_refactored_code(code: str, feedback: str = "") -> dict:
    """Return a refactored version of the code."""
    review_data = {
        "metrics": analyze_metrics(code),
        "complexity": analyze_complexity(code),
        "security": check_security(code),
        "maintainability": analyze_maintainability(code),
        "language": detect_language(code),
    }
    review_data["language"] = detect_language(code)
    review_data["rule_check"] = _check_company_rules(code, review_data)
    if feedback:
        review_data["previous_candidate_validation_feedback"] = feedback[:4000]
    try:
        return {"type": "generated_code", "code": generate_fixed_code(code, review_data)}
    except QuotaExhausted:
        return {"type": "generation_unavailable", "reason": "quota_exhausted"}
    except GenerationUnavailable:
        return {"type": "generation_unavailable", "reason": "generation_unavailable"}


if __name__ == "__main__":
    mcp.run()