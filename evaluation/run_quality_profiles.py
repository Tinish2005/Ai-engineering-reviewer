"""Developer-authored score profiles. Static review only; no submitted code executes.
Run from project root: python -m evaluation.run_quality_profiles
These intended score bands are project policy, not independent quality labels.
"""
from tools import (analyze_metrics, analyze_complexity, check_security,
                   analyze_maintainability, check_company_rules, compute_engineering_score)

PROFILES = [
    ('clean-python', 'python', 'def add(a,b):\n    """Add two values."""\n    return a+b', (95,100)),
    ('minor-python', 'python', 'import os\ndef add(a,b):\n    """Add two values."""\n    return a+b', (90,99)),
    ('undocumented-python', 'python', 'def add(a,b):\n    return a+b', (75,94)),
    ('moderate-python', 'python', 'def f(x):\n    """Return x."""\n    try:\n        return x\n    except ValueError:\n        pass', (60,79)),
    ('poor-maintainability', 'python', 'def f(x):\n    temp = 1\n    try:\n        print(x)\n    except:\n        pass\n    try:\n        return x\n    except Exception:\n        pass', (40,69)),
    ('unsafe-shell', 'python', 'import os\ndef run(command):\n    """Run a command."""\n    os.system(command)', (20,59)),
    ('multiple-high-risk', 'python', 'import os\npassword = "example-only"\ndef run(command):\n    os.system(command)', (0,49)),
    ('critical-dynamic-execution', 'python', 'def f(user_input):\n    """Evaluate input."""\n    return eval(user_input)', (0,29)),
    ('invalid-python', 'python', 'return 3', (0,19)),
    ('clean-c-limited', 'c', '#include <stdio.h>\nint main() { return 0; }', (75,85)),
    ('unchecked-bounded-input', 'c', '#include <stdio.h>\nint main(){char name[20]; scanf("%19s", name); return 0;}', (40,74)),
    ('java-limited', 'java', 'public class X { public int f(int a) { if(a>0){return 1;} else if(a<0){return 2;} return 0; } }', (60,85)),
]


def evaluate_profiles():
    results = []
    for name, language, source, band in PROFILES:
        data = {'language': language, 'metrics': analyze_metrics(source,language),
                'complexity': analyze_complexity(source,language), 'security': check_security(source,language),
                'maintainability': analyze_maintainability(source,language)}
        rules = check_company_rules(source,data)
        r = compute_engineering_score(data,rules)
        results.append({'id':name,'score':r['overall'],'raw':r['weighted_score'],'cap':r['score_cap'],
                        'expected_band':band,'passed':band[0]<=r['overall']<=band[1],
                        'rules_not_checked':rules['rules_not_checked']})
    return results


if __name__ == '__main__':
    rows=evaluate_profiles()
    print('Developer-defined score bands; not an independent assessment of code quality.')
    for r in rows:
        lo,hi=r['expected_band']; print(f"{r['id']:28} score={r['score']:3} raw={r['raw']:3} cap={r['cap']:3} expected={lo:2}-{hi:3} {'PASS' if r['passed'] else 'FAIL'}")
    print(f"{sum(r['passed'] for r in rows)}/{len(rows)} profiles within intended bands")
    raise SystemExit(0 if all(r['passed'] for r in rows) else 1)
