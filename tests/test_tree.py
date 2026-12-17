from math import log

from audit import enumerate_joint
from reference import parse
from test_elimination import evaluate
from validation import CASES, compare


def run(execute):
    single = '((Factor ((X 3)) (1 2 0)))'
    chain = CASES['chain_11']['factors']
    forest = chain[:-1] + ' ' + single[1:]
    star = '((Factor ((A 2) (B 2) (C 2)) (((1 2) (3 4)) ((0 1) (2 3)))) (Factor ((B 2)) (0 1)))'
    trees = [single, chain, forest, star]
    results = evaluate(execute, *(f'(Tree.run {fs})' for fs in trees),
                       f"(Tree.run {CASES['ring_11']['factors']})",
                       '(Tree.run ((Factor ((A 2)) (0 0))))')
    for fs, (tag, logz, rows) in zip(trees, results):
        z, exact = enumerate_joint(parse(fs))
        compare([tag,logz], ['Exact',log(z)], 'tree partition')
        compare(sorted(rows), sorted(['Belief',x,p] for x,p in exact.items()), 'tree beliefs')
    compare(results[-2:], ['Cyclic','Unsupported'], 'tree guards')
    print('PASS two-pass forests, higher arity, cycles and zero support')
