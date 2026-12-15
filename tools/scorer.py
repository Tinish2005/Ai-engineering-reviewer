def _clamp(value, lo=0, hi=100):
    return max(lo, min(hi, value))


def _security_score(security_findings):
    """
    Start at 100. Subtract per finding by severity.
    Critical: -55, High: -32, Medium: -16, Low: -6.
    """
    weights = {"critical": 55, "high": 32, "medium": 16, "low": 6, "info": 1}
    score = 100
    for f in security_findings:
        sev = f.get("severity", "info")
        score -= weights.get(sev, 5)
    return _clamp(score)


def _complexity_score(complexity):
    """
    Score based on max cyclomatic and max cognitive.
    Full marks below thresholds; steep drop above them.
    """
    max_cyc = complexity.get("cyclomatic", {}).get("max", 0)
    max_cog = complexity.get("cognitive", {}).get("max", 0)

    if max_cyc <= 5:
        cyc_score = 100
    elif max_cyc <= 10:
        cyc_score = 100 - (max_cyc - 5) * 6
    else:
        cyc_score = max(0, 70 - (max_cyc - 10) * 5)

    if max_cog <= 8:
        cog_score = 100
    elif max_cog <= 15:
        cog_score = 100 - (max_cog - 8) * 5
    else:
        cog_score = max(0, 65 - (max_cog - 15) * 4)

    return _clamp(round((cyc_score + cog_score) / 2))


def _maintainability_score(maintainability):
    """Documentation is scored separately; do not charge for missing docstrings twice."""
    weights = {"critical": 60, "high": 35, "medium": 25, "low": 8, "info": 1}
    return _clamp(100 - sum(weights.get(f.get("severity"), 2)
        for f in maintainability.get("findings", [])
        if not f.get("title", "").lower().startswith("missing docstring")))


def _documentation_score(maintainability, metrics):
    """Use measured coverage, not a target for comment volume. None means unavailable."""
    coverage = maintainability.get("docstring_coverage_pct")
    return None if coverage is None else round(_clamp(coverage))


def _rules_score(rule_check):
    """
    If rules were checked, score is % of rules passed.
    If no rules configured, return None (excluded from overall).
    """
    total = rule_check.get("rules_checked", 0)
    if total == 0:
        return None
    passed = rule_check.get("rules_passed", 0)
    return _clamp(round((passed / total) * 100))


def _verdict(score):
    if score >= 90:
        return "excellent"
    if score >= 75:
        return "good"
    if score >= 60:
        return "acceptable"
    if score >= 40:
        return "needs work"
    if score >= 20:
        return "poor"
    return "critical"


def compute_engineering_score(review_data, rule_check=None):
    """Version 3 severity-weighted heuristic rubric; not a calibrated measure of software correctness."""
    metrics = review_data.get("metrics", {})
    complexity = review_data.get("complexity", {})
    security = review_data.get("security", [])
    maintainability = review_data.get("maintainability", {})
    values = [
        ("Security", _security_score(security), 35),
        ("Complexity", _complexity_score(complexity), 25),
        ("Maintainability", _maintainability_score(maintainability), 20),
        ("Documentation", _documentation_score(maintainability, metrics), 10),
        ("Company Rules", _rules_score(rule_check) if rule_check is not None else None, 10),
    ]
    active = [(name, score, weight) for name, score, weight in values if score is not None]
    total = sum(weight for _, _, weight in active)
    # Largest remainder rounding: displayed weights sum to 100 and reproduce the score.
    weights = [weight * 100 // total for _, _, weight in active]
    order = sorted(range(len(active)), key=lambda i: -(active[i][2] * 100 % total))
    for i in order[:100 - sum(weights)]:
        weights[i] += 1
    categories = [{"name": name, "score": score, "weight_pct": weight}
                  for (name, score, _), weight in zip(active, weights)]
    raw = round(sum(c["score"] * c["weight_pct"] for c in categories) / 100)
    notes = []
    if values[3][1] is None:
        notes.append("Documentation coverage unavailable or not applicable; weight redistributed.")
    if values[4][1] is None:
        notes.append("No applicable company rules; weight redistributed.")
    incomplete = (not all(k in review_data for k in ("metrics", "complexity", "security", "maintainability"))
                  or metrics.get("code_lines", 0) <= 0
                  or complexity.get("verdict") == "unparseable"
                  or review_data.get("language") == "unknown"
                  or any("analysis incomplete" in f.get("title", "").lower()
                         for f in security + maintainability.get("findings", [])))
    severity = {f.get("severity") for f in security}
    cap = 100
    if "critical" in severity:
        cap = 29
        notes.append("Critical security finding: overall score capped at 29.")
    elif "high" in severity:
        cap = 49 if sum(f.get('severity') == 'high' for f in security) > 1 else 59
        notes.append(f"High security findings: overall score capped at {cap}.")
    elif "medium" in severity:
        cap = 74
        notes.append("Medium security finding: overall score capped at 74.")
    maintenance_severities = [f.get('severity') for f in maintainability.get('findings', [])]
    if 'critical' in maintenance_severities or 'high' in maintenance_severities:
        cap = min(cap, 69)
        notes.append('Serious maintainability finding: score capped at 69.')
    elif 'medium' in maintenance_severities:
        cap = min(cap, 79 if maintenance_severities.count('medium') == 1 else 69)
        notes.append('Material maintainability findings limit the overall score.')
    if review_data.get('language') == 'python':
        cyc = complexity.get('cyclomatic', {}).get('max', 0)
        cog = complexity.get('cognitive', {}).get('max', 0)
        if cyc > 20 or cog > 25:
            cap = min(cap, 69)
            notes.append('Very high structural complexity: score capped at 69.')
        elif cyc > 10 or cog > 15:
            cap = min(cap, 79)
            notes.append('High structural complexity: score capped at 79.')
    if rule_check:
        prohibited = any(r.get('status') == 'fail' and r.get('rule') in ('forbidden_calls', 'forbidden_imports') for r in rule_check.get('results', []))
        if prohibited:
            cap = min(cap, 84)
            notes.append('Forbidden-call/import policy violation: score capped at 84.')
    if rule_check and rule_check.get('rules_not_checked'):
        notes.append(f"{rule_check['rules_not_checked']} configured rules not checked; rule score covers only evaluated rules.")
    if incomplete:
        cap = min(cap, 39)
        notes.append("Incomplete analysis: score capped at 39; review source before relying on it.")
        if metrics.get("code_lines", 0) <= 0 or complexity.get("verdict") == "unparseable":
            cap = min(cap, 19)
            notes.append("Empty or syntactically invalid source: score capped at 19.")
    if review_data.get("language") in ("java", "c", "cpp"):
        notes.append("Non-Python analysis uses heuristic estimates; limited coverage caps score at 85.")
        cap = min(cap, 85)
    overall = min(raw, cap)
    return {"overall": overall, "verdict": "incomplete" if incomplete else _verdict(overall),
            "categories": categories, "scoring_version": "3.0", "weighted_score": raw,
            "score_cap": cap, "notes": notes}
