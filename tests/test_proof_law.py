from test_elimination import evaluate
from validation import compare

from test_proof import DAG


def run(execute):
    law = '((0.25 ((a (stv 0.6 0.5)) (b (stv 0.6 0.75)))) (0.25 ((b (stv 0.6 0.75)))) (0.5 ((a (stv 0.8 0.5)) (b (stv 1 0.75)))))'
    result,blocked,bad = evaluate(execute, f'(Law.run {DAG} c {law})',
        f'(Law.run {DAG} e {law})',f'(Law.run {DAG} c ((1 ((c (stv 0 0))))))')
    compare(result[1][1][1], ['stv',.488,.18], 'native retained')
    compare(result[2], [[['stv',.368,.135],.5],[['stv',.804,.3],.5]], 'joint, merged')
    compare(blocked[2],[['Ineligible',1]],'failure mass')
    compare(bad,'Invalid','only leaves')
