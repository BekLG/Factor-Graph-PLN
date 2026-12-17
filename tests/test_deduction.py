from test_elimination import evaluate
from validation import compare

def run(execute):
    links = '(Sentence ((Predict Lab A B 2) (stv 0.8 0.75)) (2)) (Sentence ((Predict Lab B C 3) (stv 0.4 0.9)) (1))'
    pairs = '(((At Lab 4 A) (stv 0.5 1)) ((At Lab 6 B) (stv 0.5 1)) ((At Lab 9 C) (stv 0.5 1)))'
    def td(items=links, unit='Tick', lookup=pairs):
        return f'(TD.run {items} 4 Tick {unit} {lookup})'
    out,*guards = evaluate(execute,td(),td(unit='Hour'),td(lookup='()'),
        td(links.replace('Lab B C','Lab (And B Grasp) C')),td(links.replace('(1))','(2))')))
    compare(out,['Sentence',[['Predict','Lab','A','C',5],['stv',.44,.216]],[1,2]],'ordered deduction')
    compare(guards,['Ineligible','Deferred','Ineligible','Ineligible'],'temporal guards')
