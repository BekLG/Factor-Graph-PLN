"""Compare all BP updates in execution order, retaining a replayable failing input."""
import json
from math import isclose
from pathlib import Path

from reference import parse, solve

DATA = json.loads(Path(__file__).with_name('frozen.json').read_text())
CASES = DATA['cases']
SETTINGS = DATA['settings']
FIELDS = ('variable Z', 'variable to factor', 'factor Z', 'factor to variable',
          'edge residual', 'damped factor to variable')


def compare(actual, expected, path):
    if isinstance(expected, list) and isinstance(actual, list) and len(actual) == len(expected):
        for i, (a, e) in enumerate(zip(actual, expected)):
            compare(a, e, f'{path}[{i}]')
    elif isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        if not isclose(actual, expected, abs_tol=0 if ' Z' in path else 1e-12, rel_tol=1e-12):
            raise AssertionError(f'{path}: {actual} vs {expected}')
    elif actual != expected:
        raise AssertionError(f'{path}: {actual} vs {expected}')


def validate(execute, name, factors, limit=150, tolerance=1e-9, rate=0.8):
    history, result = solve(parse(factors), limit, tolerance, rate)
    args = f'{factors} {limit} {tolerance:.16f} {rate}'
    source = f'!(println! (BP.trace {args}))\n!(println! (BP.run {args}))'
    output = execute('audit', source, True)
    lines = iter(line for line in output.splitlines() if line.startswith(('(Trace ', '(Result ')))
    try:
        for key, values in history.items():
            row = parse(next(lines, '()'))
            n = len(key)+1
            compare(row[:n], ['Trace', *key], str(key))
            fields = FIELDS if len(key) == 3 else ('global residual', 'beliefs')
            compare(len(row)-n, len(fields), str(key))
            for label, actual, expected in zip(fields, row[n:], values):
                compare(actual, expected, f'{key} {label}')
        for mode in ('trace', 'run'):
            compare(parse(next(lines, '()')), result, mode)
        compare(next(lines, None), None, 'unexpected output')
    except AssertionError as error:
        raise AssertionError(f'{name}: {error}\n{source}') from error
    return result


def run(execute):
    sweeps = 0
    for name, case in CASES.items():
        _, status, count, residual, beliefs = validate(
            execute, name, case['factors'], SETTINGS['limit'], SETTINGS['tolerance'], SETTINGS['rate'])
        compare([status, count, residual], [case[k] for k in ('status', 'sweeps', 'residual')], name)
        target = {x: v for _, x, v in beliefs}[case['target']][1]
        if abs(target-case['bp']) > 5.1e-9:  # archived to eight decimal places
            raise AssertionError((name, target, case['bp']))
        sweeps += count
    print(f'PASS {len(CASES)} frozen BP cases, {sweeps} sweeps including both directions')


def proofs(execute):
    """Replay each frozen two-link proof in premise order, independently of the agenda."""
    native, extended, expected = [], [], []
    for name, case in CASES.items():
        _, kb, target, _ = parse(case['query'])
        _, ids = parse(case['native'])
        _, (term, (_, s, c)), initial = kb[0]
        stamp = str(int(initial[0]))
        tv = f'(stv {s} {c})'
        fact = f'(Sentence ((At Lab 0 {term}) {tv}) ({stamp}))'
        remaining = [row for row in kb[1:] if row[2][0] in ids]
        for tick in (1, 2):
            (link,) = [row for row in remaining if row[1][0][1] == term]
            remaining.remove(link)
            _, ((_, start, term), (_, s, c)), (key,) = link
            rule = f'(Sentence ((Predict Lab {start} {term} 1) (stv {s} {c})) ({int(key)}))'
            fact = f'(FG.mp {fact} {rule})'
            tv = f'(Truth_ModusPonens {tv} (stv {s} {c}))'
            stamp = f'{stamp} {int(key)}'
            if tick == 1:
                # Record the intermediate ordered application as well as the final result.
                native.append(f'!(println! (Proof {name} (Sentence ((At Lab 1 {term}) {tv}) ({stamp}))))')
                extended.append(f'!(println! (Proof {name} {fact}))')
        compare(term, target, name)
        native.append(f'!(println! (Proof {name} ({tv} ({stamp}))))')
        extended.append(f'!(println! (let (Sentence ((At Lab 2 {target}) $v) $ids) {fact} '
                        f'(Proof {name} ($v $ids))))')
        query = f"!(println! (Answer {name} {case['query']}))"
        native.append(query)
        extended.extend([f"!(BP.run {case['factors']} 150 0.000000001 0.8)", query])
        expected.extend(f"({tag} {name} {case['native']})" for tag in ('Proof', 'Answer'))

    # Empty arithmetic and inadmissible overlap both yield no answer, for different reasons.
    for label, i, j, confidence in [('Empty', 1, 2, 0), ('Ineligible', 1, 1, 0.5)]:
        a, b = f'(stv 0.6 {confidence})', f'(stv 0.8 {confidence})'
        guard = f'(StampDisjoint ({i}) ({j}))'
        native.append(f'!(println! (Proof {label} {guard} '
                      f'(collapse (if {guard} (Truth_Revision {a} {b}) (empty)))))')
        extended.append(f'!(println! (Proof {label} {guard} (collapse (FG.revise '
                        f'(Sentence (A {a}) ({i})) (Sentence (A {b}) ({j}))))))')

    def records(program, enabled):
        out = execute('proofs', '\n'.join(program), enabled)
        return [line for line in out.splitlines() if line.startswith(('(Proof ', '(Answer '))]

    baseline = records(native, False)
    compare(len(baseline), 3*len(CASES)+2, 'proof count')
    compare(baseline[-2:], ['(Proof Empty true ())', '(Proof Ineligible false ())'], 'statuses')
    compare([v for i, v in enumerate(baseline[:-2]) if i%3], expected, 'frozen proofs')
    compare(records(extended, True), baseline, 'ordered proof replay')
    print('PASS native and temporal proof replay, ordered MP steps, stamps and eligibility')
