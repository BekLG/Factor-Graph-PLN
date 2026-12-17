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
