from test_elimination import evaluate
from validation import compare

def run(execute):
    fs = '((Param p ((A 2))) (Param p ((B 2))))'
    samples = '((Case 1 ((p (0.8535533905932737 0.1464466094067262)))) (Case 1 ((p (0.1464466094067262 0.8535533905932737)))))'
    base = f'{fs} B 1 ((A 1))'
    read = '(FG.posterior (FG.ingest (FG.new (Predict Lab A B 1) 0.5 0.5 0.02) (Row 1 0 1 1 Hit)))'
    prior,post,zero,mean,var = evaluate(execute, f'(Infer.run {base} Prior {samples})',
        f'(Infer.run {base} Posterior {samples})', f'(Infer.run {base} Prior ((Case 1 ((p (1 0))))))',
        f'(FG.mean {read})', f'(FG.variance {read})')
    compare(prior, ['Moments',mean,var,[.1464466094067262,.8535533905932737],4/3], 'Beta')
    compare(post[1], .5, 'avoid double update')
    compare(zero, 'Unsupported', 'all excluded')
