from test_elimination import evaluate
from validation import CASES, compare


def run(execute):
    ring = CASES['ring_11']['factors']
    mixed = ring[:-1] + ' (Factor ((X 2)) (2 3)))'
    one, many, low, cap, tiny, zero = evaluate(execute,
        f'(Hybrid.run {mixed} (C X) 64 150)',
        f'(Hybrid.run {ring} (A C) 64 150)',
        f'(Hybrid.run {ring} (C) 32 150)',
        f'(Hybrid.run {ring} (C) 32 1)',
        f'(Hybrid.run {ring} (C) 8 150)',
        '(Hybrid.run ((Factor ((X 2)) (0 0))) (X) 64 150)')
    compare([r[:2] for r in one], [['Elimination','Exact'],['Tree','Exact']], 'components')
    compare(one[0][-1][0][2][1], CASES['ring_11']['exact'], 'single target')
    compare(many[0][:2], ['Junction','Exact'], 'reuse')
    compare(many[0][-1][-1], one[0][-1][0], 'same marginal')
    compare(low[0][:3], ['Loopy','Approximate','Converged'], 'fallback')
    compare(cap[0][:3], ['Loopy','Approximate','Limit'], 'sweep cap')
    compare(tiny[0][0], 'OverBudget', 'input too big')
    compare(zero, [['Tree','Unsupported']], 'zero support')
    print('PASS hybrid solver selection, limits and support')
