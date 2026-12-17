from test_elimination import evaluate
from validation import compare

DAG = """((a (Leaf (Sentence ((At Lab 1 A) (stv 0.6 0.5)) (1))))
          (b (Leaf (Sentence ((Predict Lab A B 2) (stv 0.8 0.75)) (2))))
          (c (MP a b)) (d (Neg c)) (e (Rev c c)))"""


def run(execute):
    empty = DAG.replace('0.6 0.5','0.6 0').replace('(MP a b)', '(Rev a f)')[:-1] + ' (f (Leaf (Sentence ((At Lab 1 A) (stv 0.2 0)) (4)))))'
    a,b,c,d = evaluate(execute, f'(Proof.run {DAG} c)', f'(Proof.run {DAG} e)',
        f'(Proof.run {empty} c)',
        f'(let $v (Proof.run {DAG} d) (Proof.eval {DAG} c $v))')
    compare(a[1:3], ['c',['Sentence',[['At','Lab',3,'B'],['stv',.488,.18]],[1,2]]], 'MP')
    compare([b[2],c[2]], ['Ineligible','Empty'], 'statuses')
    compare([d[2],len(d[3])], [a[2],4], 'shared cache')
    changed = DAG.replace('0.6 0.5','0.5 0.5')
    r, = evaluate(execute, f'(Proof.eval {changed} c (Proof.run {DAG} c))')
    compare(r[2][1][1][1], .41, 'snapshot isolation')
