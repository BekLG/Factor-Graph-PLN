"""Held-out predictive scores and the uncertainty attributable to a shared parameter."""
import csv
from math import log
from random import Random
from statistics import mean

from .cases import seeds
from .metrics import groups, read, write
from .workloads import timed


def episode(seed, independent):
    rng = Random(seed+500000)
    theta = rng.betavariate(2,2)
    history = [int(rng.random() < theta) for _ in range(12)]
    if independent:
        theta = rng.betavariate(2,2)
    state = rng.randrange(2)
    frames = []
    for _ in range(10):
        state = int(rng.random() < (.85 if state else .15))
        frames.append(int(rng.random() < (.9 if state else .1)))
    outcomes = [int(rng.random() < (theta if state else .02)) for _ in range(32)]
    return dict(history=history,frames=frames,theta=theta,state=state,outcomes=outcomes)


def forecast(data,delay,temporal,sharing):
    history = data['history'] if sharing else []
    a,b = 2+sum(history),2+len(history)-sum(history)
    q = .5
    for i,y in enumerate(data['frames']):
        q = .15+.70*q if temporal else .5
        if i < len(data['frames'])-delay:
            lo,hi = (.1,.9) if y else (.9,.1)
            q = q*hi/(q*hi+(1-q)*lo)
    p = q*a/(a+b)+(1-q)*.02
    v = q*q*a*b/((a+b)**2*(a+b+1))
    return dict(p=p,variance=v,noise=p*(1-p)-v,visibility=q)


def losses(p,outcomes):
    safe = min(1-1e-12,max(1e-12,p))
    return (mean((p-y)**2 for y in outcomes),
            -mean(log(safe if y else 1-safe) for y in outcomes))


def errors(row):
    diffs = [abs(p*(1-p)-t*(1-t)) for p,t in zip(row['p'],row['truth']) if p is not None]
    return (mean(diffs) if diffs else None,
            abs(row['logz']-row['exact_logz']) if 'logz' in row else None)


def graph_scores(folder):
    # Expected Bernoulli variance and absolute log partition error.
    rows = [r for mode in ('single','all') for f in sorted(folder.glob(f'*-{mode}.jsonl.gz'))
            for r in read(f)]
    with (folder/'uncertainty.csv').open('w',newline='') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow(['case','workload','phase','method','variance_mae','log_partition_mae'])
        for key,group in sorted(groups(rows).items()):
            scores = []
            for column in zip(*(errors(r) for r in group)):
                valid = [x for x in column if x is not None]
                scores.append(mean(valid) if valid else None)
            writer.writerow([*key,*scores])


def simulate(execute,folder):
    rows, checks = [], []
    for seed in seeds():
        for independent in (False,True):
            data = episode(seed,independent)
            for delay in (0,3,7):
                for temporal,sharing in ((True,True),(False,True),(True,False)):
                    y = forecast(data,delay,temporal,sharing)
                    brier,nll = losses(y['p'],data['outcomes'])
                    true_p = y['visibility']*data['theta']+(1-y['visibility'])*.02
                    rows.append(dict(y,seed=seed,independent=independent,delay=delay,
                                     temporal=temporal,sharing=sharing,brier=brier,nll=nll,
                                     theta=data['theta'],hits=sum(data['outcomes']),
                                     squared_parameter_error=(y['p']-true_p)**2))
                    if not independent:
                        steps = []
                        for i,f in enumerate(data['frames']):
                            like = ('0.1 0.9' if f else '0.9 0.1') if i < 10-delay else '1 1'
                            transition = '0.85 0.15' if temporal else '0.5 0.5'
                            steps.append(f'(Step {transition} {like})')
                        history = data['history'] if sharing else []
                        a,b = 2+sum(history),2+len(history)-sum(history)
                        expr = (f"(let* (($q (FG.filter 0.5 ({' '.join(steps)}))) "
                                f"($mix (Mix {a} {b} (1) 1))) "
                                "((FG.dot $q (Pair 0.02 (FG.mean $mix))) (* (* $q $q) (FG.variance $mix))))")
                        checks.append((expr,y))
    for (_,answer),(_,y) in zip(timed(execute,[e for e,_ in checks],True), checks):
        if abs(answer[0]-y['p'])>1e-12 or abs(answer[1]-y['variance'])>1e-12:
            raise AssertionError((answer,y))
    write(folder/'episodes.jsonl.gz',rows)
    graph_scores(folder)
    evidence_scores(execute,folder)
    print('PASS',len(checks),'native temporal checks and',len(rows),'forecast rows')


def log_evidence(base, conditioned):
    return conditioned['logz']-base['logz']


def evidence_scores(execute, folder):
    from audit import render
    from .cases import designs, make
    from .methods import importance
    cfg = next(c for c in designs() if c['name']=='observed4')
    expressions, cases = [], []
    for seed in seeds():
        for update in (False,True):
            data = make(cfg,seed,update)
            base = dict(data,fs=data['fs'][:-1])
            approx = log_evidence(importance(base,['X3'],seed+12345),
                                  importance(data,['X3'],seed+12345))
            q = data['prior']
            for x,y,strength in data['edges'][:2]:
                q = q*strength+(1-q)*.02
            expressions.append(f"(VE.run {render(base['fs'])} X3 ((X2 1)) ())")
            cases.append((seed,update,log(q),approx))
    rows = []
    for (seed,update,truth,approx),(_,answer) in zip(cases,timed(execute,expressions,True)):
        exact = answer[2]-answer[1]
        if abs(exact-truth)>1e-12:
            raise AssertionError((truth,exact))
        rows.append(dict(seed=seed,update=update,truth=truth,ve=exact,importance=approx))
    write(folder/'evidence.jsonl.gz',rows)
