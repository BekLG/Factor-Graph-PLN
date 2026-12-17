from validation import compare
from test_elimination import evaluate


def run(execute):
    from evaluation.forecast import episode, forecast, losses, errors
    x = episode(17,0)
    for delay in (0,3):
        y = forecast(x,delay,True,True)
        compare(y['noise']+y['variance'], y['p']*(1-y['p']), 'total variance')
        changed = dict(x,outcomes=[1-v for v in x['outcomes']])
        compare(forecast(changed,delay,True,True),y,'held-out split')
        if delay:
            late = dict(x,frames=x['frames'][:-3]+[1,1,1])
            compare(forecast(late,delay,True,True),y,'no future frames')
    known = dict(x,frames=[1],history=[1,0])
    q, = evaluate(execute,'(FG.filter 0.5 ((Step 0.85 0.15 0.1 0.9)))')
    compare(forecast(known,0,True,True)['p'],q*.5+(1-q)*.02,'native filter')
    compare(losses(.5,[1,0])[0],.25,'Brier')
    compare(errors(dict(truth=[.5],p=[.25],logz=-2,exact_logz=-1)),
            (.0625,1),'variance and log partition')
    from evaluation.forecast import log_evidence
    compare(log_evidence(dict(logz=-2),dict(logz=-3)), -1, 'conditioned minus base')
