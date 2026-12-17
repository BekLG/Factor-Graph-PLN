from test_elimination import evaluate
from validation import compare

SPACE = """((Arc link ((x A) (y B)) Lab 1 v1 p owner (Factor ((x 2) (y 2)) ((1 0) (0 1))))
(Arc link ((y B) (x A)) Lab 1 v1 p owner (Factor ((x 2) (y 2)) ((1 0) (0 1))))
(Arc next ((x B) (y C)) Lab 2 v1 q owner (Factor ((x 2) (y 2)) ((1 0) (0 1))))
(Obs cam Lab 2 v1 (Factor ((C 2)) (0 1)))
(Obs cam Lab 2 v1 (Factor ((C 2)) (0 1))))"""


def run(execute):
    def compile_(space, budget):
        return f'(Ground.run {space} B Lab 1 2 v1 {budget})'
    full,cut,bad,domain,zero = evaluate(execute, compile_(SPACE,4), compile_(SPACE,1),
        compile_(SPACE.replace('q owner','p other'),4),
        compile_(SPACE.replace('(C 2)) (0 1)','(C 3)) (0 1 1)'),4),
        compile_(SPACE.replace('(C 2)) (0 1)','(C 2)) (0 0)'),4))
    compare([full[0],len(full[1]),full[2]], ['Compiled',3,[]], 'closure')
    compare(sorted(cut[2]), ['A','C'], 'frontier')
    compare([bad,domain,zero], ['Invalid']*3, 'validation')
