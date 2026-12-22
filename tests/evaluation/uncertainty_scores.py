"""Score latent probabilities separately from future binary observations."""
from hashlib import sha256
import json
from math import isfinite, log
from statistics import mean

from .dependence import COUNTS, PRIORS
from .splits import write


def calibration(probabilities, labels):
    if not labels or len(labels)!=len(probabilities):
        raise ValueError('unpaired forecasts')
    buckets = [[] for _ in range(10)]
    brier, nll = [], []
    for p,y in zip(probabilities,labels):
        if not 0<=p<=1 or y not in (0,1):
            raise ValueError('invalid forecast')
        buckets[min(9,int(p*10))].append((p,y))
        brier.append((p-y)**2)
        clipped = max(1e-12,min(1-1e-12,p))
        nll.append(-log(clipped if y else 1-clipped))
    bins = []
    for i,items in enumerate(buckets):
        bins.append(dict(lower=i/10,count=len(items),
                         predicted=mean(p for p,y in items) if items else None,
                         observed=mean(y for p,y in items) if items else None))
    ece = sum(b['count']*abs(b['predicted']-b['observed']) for b in bins if b['count'])/len(labels)
    return dict(brier=mean(brier),nll=mean(nll),ece=ece,bins=bins)


def interval_stats(intervals, truth):
    if not truth or len(truth)!=len(intervals):
        raise ValueError('unpaired intervals')
    hits, widths = 0,[]
    for (lo,hi),q in zip(intervals,truth):
        if not 0<=lo<=hi<=1 or not 0<=q<=1:
            raise ValueError('invalid interval or parameter')
        hits += int(lo<=q<=hi)
        widths.append(hi-lo)
    return dict(hits=hits,coverage=hits/len(truth),width=mean(widths),nominal=.95)


def summarize(group,refs,preds):
    keys = [c['id'] for c in group]
    q = [c['truth']['q'] for c in group]
    labels = [int(all(c['truth']['future'])) for c in group]
    exact = [refs[k]['exact'] for k in keys]
    summary = dict(n=len(keys), successes=sum(labels),
                   parameter_variance=mean(r['variance'] for r in exact),
                   outcome_noise=mean(r['mean']*(1-r['mean'])-r['variance'] for r in exact))
    for method in ('plugin','jeffreys','propagated'):
        values = [preds[k][method] for k in keys]
        estimates = [v['mean'] for v in values]
        errors = [p-r['mean'] for p,r in zip(estimates,exact)]
        stats = dict(mean_mae=mean(map(abs,errors)),latent_mae=mean(abs(p-y) for p,y in zip(estimates,q)),
                     excess_squared_loss=mean(e*e for e in errors),
                     calibration=calibration(estimates,labels),interval=None,variance_mae=None)
        if method=='propagated':
            stats['variance_mae'] = mean(abs(v['variance']-r['variance']) for v,r in zip(values,exact))
            stats['interval'] = interval_stats([v['interval'] for v in values],q)
        else:
            # E[(Q - point)^2] = Var(Q) + (E[Q] - point)^2.
            stats['point_mass_loss'] = summary['parameter_variance']+stats['excess_squared_loss']
        summary[method] = stats
    return summary


def analyse(inputs, output):
    raw = (inputs/'uncertainty-trials.jsonl').read_bytes()
    cases = [json.loads(line) for line in raw.splitlines()]
    ids = {c['id'] for c in cases}
    def load(folder,name):
        data = json.loads((folder/f'uncertainty-{name}.json').read_text())
        if (data['sha256']!=sha256(raw).hexdigest() or set(data['rows'])!=ids
                or len(ids)!=len(cases)):
            raise ValueError('mismatched uncertainty inputs')
        return data['rows']
    refs = load(inputs,'reference')
    preds = load(output,'predictions')
    worst = {}
    for key in ('mean','variance'):
        errors = [abs(preds[i]['propagated'][key]-refs[i]['exact'][key]) for i in ids]
        if any(not isfinite(e) or e>1e-10 for e in errors):
            raise ValueError(f'posterior {key} disagreement')
        worst[key] = max(errors)
    random = [c for c in cases if not c['fixed']]
    def score(group):
        return summarize(group,refs,preds)
    return dict(max_error=worst,all=score(random),
                controls={c['id']:refs[c['id']]['exact'] for c in cases if c['fixed']},
                by_design={d:score([c for c in random if c['design']==d]) for d in PRIORS},
                by_count={str(n):score([c for c in random if c['n']==n]) for n in COUNTS})


def report(inputs,output):
    write(output,'uncertainty-scores.json',analyse(inputs,output))
