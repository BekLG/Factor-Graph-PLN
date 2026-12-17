from test_elimination import evaluate
from validation import CASES, compare


def run(execute):
    chain = CASES['chain_11']['factors']
    ring = CASES['ring_11']['factors']
    # On this square A would add B-D (cost 6), B adds A-C (cost 4).
    square = ('((Factor ((A 2) (B 3)) ((1 1 1) (1 1 1))) '
              '(Factor ((B 3) (C 2)) ((1 1) (1 1) (1 1))) '
              '(Factor ((C 2) (D 2)) ((1 1) (1 1))) '
              '(Factor ((D 2) (A 2)) ((1 1) (1 1))))')
    a,b,c,d,e = evaluate(execute, f'(Plan.run {chain} MinFill 32)',
        f'(Plan.run {ring} Weighted 64)', f'(Plan.run {ring} MinFill 63)',
        f'(Plan.run {square} MinFill 1000)', f'(Plan.run {square} Weighted 1000)')
    compare(a[:3], ['Plan',1,32], 'chain')
    compare(b[:3], ['Plan',2,64], 'triangle')
    compare(c[:3], ['OverBudget',2,64], 'budget')
    compare([d[3][0],e[3][0]], ['A','B'], 'weighted tie break')
    print('PASS induced width, min-fill, weighted fill and budget')
