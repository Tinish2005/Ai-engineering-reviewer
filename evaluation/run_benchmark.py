"""Curated static-analysis benchmark; snippets are never executed.
Run from project root: python -m evaluation.run_benchmark
"""
import argparse
import json
from pathlib import Path
from collections import Counter
from tools.security import check_security
from tools.maintainability import analyze_maintainability
from tools.complexity import analyze_complexity

ROOT = Path(__file__).resolve().parent


def evaluate(cases):
    results = []
    totals = {name: Counter() for name in ('security', 'maintainability')}
    for case in cases:
        kind, code = case['kind'], case['code']
        row = {'id': case['id'], 'kind': kind}
        if kind == 'complexity':
            actual = analyze_complexity(code, 'python')
            observed = [actual['cyclomatic']['max'], actual['cognitive']['max']]
            row.update(expected=case['expected'], observed=observed, passed=observed == case['expected'])
        else:
            findings = check_security(code, 'python') if kind == 'security' else analyze_maintainability(code, 'python')['findings']
            # Exact finding title, severity and line. Counts preserve duplicates.
            expected = Counter(tuple(x) for x in case['expected'])
            observed = Counter((x['title'], x['severity'], x['location']['line']) for x in findings)
            tp = sum((expected & observed).values())
            fp = sum((observed - expected).values())
            fn = sum((expected - observed).values())
            totals[kind].update(tp=tp, fp=fp, fn=fn)
            row.update(expected=list(expected.elements()), observed=list(observed.elements()), tp=tp, fp=fp, fn=fn, passed=fp == fn == 0)
        results.append(row)
    metrics = {}
    for name, c in totals.items():
        tp, fp, fn = (c[k] for k in ('tp','fp','fn'))
        metrics[name] = dict(tp=tp, fp=fp, fn=fn,
            precision=tp/(tp+fp) if tp+fp else None,
            recall=tp/(tp+fn) if tp+fn else None,
            f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None)
    for name in (*totals, 'complexity'):
        subset = [r for r in results if r['kind'] == name]
        metrics.setdefault(name, {}).update(cases=len(subset), exact_matches=sum(r['passed'] for r in subset))
    return {'benchmark_version':'1.0', 'scope':'Curated Python snippets; not an independent or representative accuracy estimate.', 'metrics':metrics, 'cases':results}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, help='Optional JSON report path')
    args = p.parse_args()
    report = evaluate(json.loads((ROOT/'cases.json').read_text(encoding='utf-8')))
    print(report['scope'])
    for name, m in report['metrics'].items():
        print(f"{name}: {m['exact_matches']}/{m['cases']} exact cases")
        if 'precision' in m:
            print('  TP={tp} FP={fp} FN={fn}'.format(**m))
            print('  '+', '.join(f'{k}={m[k]:.1%}' if m[k] is not None else f'{k}=N/A' for k in ('precision','recall','f1')))
    for row in report['cases']:
        if not row['passed']:
            print('MISMATCH:', row['id'], 'expected:', row['expected'], 'observed:', row['observed'])
    if args.output:
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    # Known benchmark misses are reported, not hidden or treated as suite infrastructure failures.

if __name__ == '__main__':
    main()
