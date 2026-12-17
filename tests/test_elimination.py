from math import log

from audit import enumerate_joint
from reference import parse
from validation import CASES, compare


def evaluate(execute, *expressions):
    program = '\n'.join(f'!(println! (Check (collapse {e})))' for e in expressions)
    rows = [parse(line)[1] for line in execute('exact', program, True).splitlines()
            if line.startswith('(Check ')]
    compare(len(rows), len(expressions), 'answer count')
    for expr, row in zip(expressions, rows):
        if len(row) != 1 or row[0] == parse(expr):
            raise AssertionError((expr, row))
    return [row[0] for row in rows]


def run(execute):
    ring = CASES['ring_11']['factors']
    fs = ring[:-1] + ' (Factor ((D 3) (A 2)) ((2 0) (1 3) (0 1))))'
    z, prior = enumerate_joint(parse(fs))
    ze, cond = enumerate_joint(parse(fs) + parse('((Factor ((D 3)) (0 1 0)))'))
    a, b, c, impossible = evaluate(execute,
        f'(VE.run {fs} C ((D 1)) (A B D))',
        f'(VE.run {fs} C ((D 1)) (D B A))',
        f'(VE.run {fs} A () ())',
        f'(VE.run {fs} C ((A 1) (D 0)) ())')
    for result in (a, b):
        compare(result, ['Exact', log(z), log(ze), ['Belief','C',cond['C']]], 'evidence')
    compare(c, ['Exact',log(z),log(z),['Belief','A',prior['A']]], 'prior')
    compare(impossible, 'Unsupported', 'impossible evidence')
    print('PASS variable elimination orders, finite evidence and normalizers')
