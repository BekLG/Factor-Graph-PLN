"""Recovery, ordering, queue and latency summaries from paired requests."""
import json
from statistics import mean, median
import numpy as np

from .analysis import interval, write
from .design import read_rows
from .diagnostics import replay
from .engines import Worker
from .search import BASE, MODES, NATIVE, RANDOM, Experiment, traced_worker, witness

EXPANDED = 'q128-s96-b256-original'
PARENT = 'q128-s96-original'
DEADLINES = (1,2,5,10,25,50,100,250)


class Expanded(Experiment):
    """Exploratory confirmation on every target after the residual experiment."""
    def job(self,i,mode,variant='',beliefs=256):
        return super().job(i,mode,variant,256)

    def run_expanded(self):
        with traced_worker() as w:
            self.batches('expanded',PARENT,self.ids,w,beliefs=256)
        with Worker('PLN') as w:
            for n in range(4):
                self.batches(f'expanded{n}',PARENT,self.sample if n else self.ids,
                             w,beliefs=256,timed=True)
        self.status('expanded','AWAITING_AUDIT')


def accepted(r):
    return r['status']=='answer' and r['score']>=.5


def stats(rows):
    times = [r['total'] for r in rows]
    wall = sum(r['batch_ms'] for r in rows)
    proofs = any('stamps' in r and 'scopes' not in r for r in rows)
    out = dict(n=len(rows),accepted=sum(map(accepted,rows)),answered=sum(
        r['status']=='answer' for r in rows),abstained=sum(r['status']!='answer' for r in rows),
        unsupported=0,nonconvergence=sum(r['status']=='nonconvergence' for r in rows),
        valid=sum(bool(r['valid']) for r in rows) if proofs else None,
        median=median(times),mean=mean(times),maximum=max(times),wall_s=wall/1000,
        accepted_s=1000*sum(map(accepted,rows))/wall,peak_mib=max(r['rss'] for r in rows)/2**20,
        startup_s=rows[0]['startup'],solve_median=median(r['solve_ms'] for r in rows))
    for p in (90,95,99):
        out['p'+str(p)] = float(np.percentile(times,p))
    parts = ('lookup','adapt','compile_ms','solve_ms','extract_ms','validation')
    for part in parts:
        out[part] = mean(r[part] for r in rows)
    out['transport_reset'] = out['mean']-sum(out[k] for k in parts)
    for t in DEADLINES:
        within = [r for r in rows if r['total']<=t]
        out[f'accepted_{t}'] = sum(map(accepted,within))
        out[f'proofs_{t}'] = sum(bool(r['valid']) for r in within) if proofs else None
    return out


def summarize(exp):
    dest = exp.dest/'analysis'
    old = {r['id'].split('/',1)[1] for r in read_rows(exp.root/'analysis/search.gz')}
    residual = json.loads((exp.dest/'residual.json').read_text())
    oracle = exp.batches('oracle',BASE,exp.fail,variant='oracle')
    filtered = {r['i']:r for r in exp.batches('filter',BASE,
                [i for i in exp.ids if exp.cases[i]['class_selected']],variant='filter')}
    failures = {}
    for r in oracle:
        i = r['i']
        failures[i] = dict(id=r['id'],previous=exp.cases[i]['pair'] in old,
                           k=len(exp.links[i]),oracle=r['valid'],path=r['evidence'],
                           stamps=r['stamps'],confidence=r['confidence'])
    times, search, cases, orders, paired, repeats = [],[],[],[],[],[]
    sources = [r['x'] for r in exp.cases]
    baseline = [exp.ref[i]['valid'] is True for i in exp.ids]
    for mode in MODES+[EXPANDED]:
        extra = mode==EXPANDED
        key = PARENT if extra else mode
        beliefs = 256 if extra else 100
        def timing(n):
            return exp.batches(('expanded' if extra else 'time')+str(n),key,
                               exp.sample if n else exp.ids,beliefs=beliefs,timed=True)
        rows = timing(0)
        sample = [timing(n) for n in (1,2,3)]
        if any(r['raw']!=rows[r['i']]['raw'] for rep in sample for r in rep):
            raise ValueError('unstable repeats '+mode)
        times.append(dict(mode=mode,**stats(rows)))
        repeats.append(dict(mode=mode,unique=len(exp.sample),**stats(sum(sample,[]))))
        if mode==BASE:
            base = rows
        for field,fn in [('recovery',lambda r:int(accepted(r))),('milliseconds',lambda r:r['total'])]:
            paired.append(dict(mode=mode,metric=field,**interval(
                [fn(r)-fn(b) for r,b in zip(rows,base,strict=True)],sources)))
        if key not in NATIVE:
            continue
        traced = exp.batches('expanded' if extra else 'search',key,exp.ids,beliefs=beliefs)
        for r,t in zip(traced,rows,strict=True):
            i = r['i']
            if (r['raw']!=t['raw'] or r['selections']!=t['selections'] or
                    [s for s in r['trace'].splitlines() if s.startswith('(SELECTED ')]!=
                    t['trace'].splitlines()):
                raise ValueError(('instrumentation',mode,i))
            if not witness(sources[i],exp.cases[i]['y'],exp.links[i]):
                raise ValueError('missing path')
            if r['valid']:
                expected = replay(sources[i],exp.cases[i]['y'],exp.links[i],r['stamps'])
                if expected is None or not np.allclose(expected,[r['score'],r['confidence']],rtol=0,atol=1e-10):
                    raise ValueError(('proof',mode,i))
            if i in failures:
                failures[i][mode] = accepted(r)
            cases.append(dict(mode=mode,id=r['id'],k=len(r['evidence']),ms=t['total'],
                              **{k:r[k] for k in ('score','confidence','stamps','selections',
                                                  'pruned','evicted','remaining','status')}))
        if mode==BASE:
            default = traced
        search.append(dict(mode=mode,supported=len(traced),answered=sum(r['status']=='answer' for r in rows),
            accepted=sum(map(accepted,rows)),valid=sum(bool(r['valid']) for r in rows),
            gained=sum(accepted(r) and not b for r,b in zip(rows,baseline)),
            lost=sum(not accepted(r) and b for r,b in zip(rows,baseline)),
            net=sum(map(accepted,rows))-sum(baseline),selections=mean(r['selections'] for r in traced),
            task_pruned=sum(r['pruned']>0 for r in traced),belief_pruned=sum(r['evicted']>0 for r in traced),
            exhausted=sum(r['remaining']==0 for r in traced),no_proof=sum(not r['raw'] for r in rows),
            mean_strength=mean(r['score'] for r in rows if r['valid']),
            mean_confidence=mean(r['confidence'] for r in rows if r['valid']),
            timeouts=0,failures=0,**{k:times[-1][k] for k in ('median','peak_mib','wall_s','nonconvergence')}))
    for t in times:
        t['frontier'] = not any(s['median']<=t['median'] and s['accepted']>=t['accepted']
            and (s['median']<t['median'] or s['accepted']>t['accepted']) for s in times)
    capacities = []
    for b in (100,256,512):
        for mode in NATIVE:
            rows = exp.batches('belief'+str(b),mode,residual,beliefs=b)
            capacities.append(dict(mode=mode,beliefs=b,n=len(rows),valid=sum(map(accepted,rows)),
                                   evicted=sum(r['evicted']>0 for r in rows)))
    for mode in RANDOM:
        trials = [exp.batches(f'perm{seed}',mode,exp.fail+exp.match,variant=seed) for seed in range(10)]
        for group in zip(*trials,strict=True):
            i = group[0]['i']
            if any(sorted(r['evidence'])!=sorted(exp.cases[i]['ids']) for r in group):
                raise ValueError('changed evidence')
            solved = [r for r in group if r['valid']]
            row = dict(mode=mode,id=group[0]['id'],failure=i in exp.fail,k=len(exp.links[i]),
                       solved=len(solved),probability=len(solved)/len(group),
                       distinct_paths=len({tuple(r['stamps']) for r in solved}))
            for k in ('solve_ms','score','confidence'):
                values = [r[k] for r in group if r[k] is not None]
                if values:
                    row[k+'_min'],row[k+'_max'] = min(values),max(values)
            orders.append(row)
    transitions = []
    for i,r in enumerate(default):
        f = filtered.get(i,{})
        transitions.append(dict(id=r['id'],eligible=exp.cases[i]['eligible'],before=accepted(r),
            after=bool(f.get('valid')),supported=bool(f),before_k=len(r['evidence']),
            after_k=len(exp.job(i,BASE,'filter')['links']),before_pruned=r['pruned'],
            after_pruned=f.get('pruned'),before_evicted=r['evicted'],after_evicted=f.get('evicted')))
    for i,r in failures.items():
        r['category'] = ('belief-sensitive' if not r[PARENT] and r[EXPANDED] else
                         'search-sensitive' if r[EXPANDED] else 'unresolved')
    for name,data in [('search',search),('timing',times),('repeats',repeats),('paired',paired),
                      ('failures',list(failures.values())),('beliefs',capacities),('orders',orders),
                      ('filter',transitions),('proofs',cases)]:
        write(dest/(name+'.csv'),data)


def confirm(exp,execute=True):
    """Time the exploratory arm alongside all defaults under the same host layout."""
    from contextlib import ExitStack
    from copy import copy
    from functools import partial
    from .search import ARMS, arm
    modes = [BASE,EXPANDED,*ARMS[1:]]
    times, repeats, contrast = [],[],[]
    data = {}
    with ExitStack() as stack:
        workers = {a:stack.enter_context(Worker(a)) if execute else None for a in ARMS}
        for n in range(4):
            for mode in modes[n:]+modes[:n]:
                extra = mode==EXPANDED
                key = PARENT if extra else mode
                b = 256 if extra else 100
                dest = 'confirm'+str(n)
                ids = exp.sample if n else exp.ids
                runner = copy(exp) if extra else exp
                if extra:
                    runner.job = partial(exp.job,beliefs=256)
                rows = runner.batches(dest,key,ids,workers[arm(key)],beliefs=b,timed=True)
                exp.done,exp.reused = runner.done,runner.reused
                data[mode,n] = rows
    for mode in modes:
        rows = data[mode,0]
        other = data[BASE,0]
        sample = [data[mode,n] for n in (1,2,3)]
        if any(r['raw']!=rows[r['i']]['raw'] for rep in sample for r in rep):
            raise ValueError('confirmation drift')
        times.append(dict(mode=mode,**stats(rows)))
        repeats.append(dict(mode=mode,unique=len(exp.sample),**stats(sum(sample,[]))))
        for field,fn in [('recovery',lambda r:int(accepted(r))),('ms',lambda r:r['total']),
                         ('solver_ms',lambda r:r['solve_ms'])]:
            contrast.append(dict(mode=mode,metric=field,**interval(
                [fn(r)-fn(b) for r,b in zip(rows,other,strict=True)],[r['x'] for r in exp.cases])))
    for name,records in [('comparison',times),('confirm_repeats',repeats),('contrasts',contrast)]:
        write(exp.dest/f'analysis/{name}.csv',records)
