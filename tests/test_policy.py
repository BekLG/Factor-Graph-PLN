from test_elimination import evaluate
from validation import compare

def run(execute):
    # Starting visible, paths 100,101,110,111 have masses 1/4,1/4,1/6,1/3.
    # A joint sensor weights them by 1,2,3,4 respectively.
    seq,plan,shared,ratio,bad = evaluate(execute,
        '(Policy.sequence 1 1 1 0.5 (0 1 2) ((Factor ((1 2) (2 2)) ((1 2) (3 4)))))',
        '(Policy.plan ((0.5 0.2 0.3) (0.5 0.8 0.9)))',
        '(Policy.repeat 1 1)', '(Policy.sensor 0.8 0.2)', '(Policy.sensor 0.8 0)')
    compare(seq,['Moments',22/31, (22/31)*(9/31),[3/31,6/31,6/31,16/31],961/337],'trajectory')
    compare(plan,['Plan',.39,.09],'covariance')
    compare(shared,1/3,'shared reliability')
    compare(ratio,['Pair',1,16],'prior correction')
    compare(bad,'Invalid','degenerate prevalence')
