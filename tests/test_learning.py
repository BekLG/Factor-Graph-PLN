from test_elimination import evaluate
from validation import compare

def run(execute):
    rows = ('((TrialData 1 t1 a s1 red Hit) (TrialData 1 t1 a s1 red Hit) '
            '(TrialData 2 t2 b s2 blue Miss) (TrialData 3 t3 c s3 blue Inferred) '
            '(TrialData 4 t4 d shared red Miss) (TrialData 5 t5 e s5 red Hit) '
            '(TrialData 6 t6 f s6 blue Miss) (TrialData 8 t7 g shared red Hit))')
    train = f'(Learn.run {rows} 5 8 (Model 3 old cached) '
    good,bad = evaluate(execute,train+'0.2)',train+'0.01)')
    compare(good[0],'Published','publish')
    compare(good[1][1],4,'version')
    compare(good[1][2][:3],['Fit','Grouped',.5],'validation')
    compare(good[1][2][3], [['red',1.5,.5],['blue',.5,1.5]],'unique training only')
    compare(good[1][3],[],'expiry')
    compare(good[2],.0625,'held out brier')
    compare(bad[:2],['Rejected',['Model',3,'old','cached']],'retain')
