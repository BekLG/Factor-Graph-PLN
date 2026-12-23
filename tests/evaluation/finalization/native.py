"""Frozen expanded search. Inputs are rebuilt from the original masked plan."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from functools import lru_cache
import json
import re
from statistics import mean
from time import monotonic

import numpy as np
from ..controls import study
from ..controls.analysis import judge, write
from ..controls.assurance import cached
from ..controls.design import assign, digest, inputs, read_rows, schedules
from ..controls.engines import prepare
from ..controls.search import traced_worker

BUDGET = dict(tasks=128,steps=96,beliefs=256)
CONF = (.2,.35,.4,.45,.6,.9)
PILOT = ('S0','S1-0','S2-0','S3-0')


@lru_cache(maxsize=4)
def mapping(setting):
    if setting.startswith('conf-'):
        return np.ones(101296),np.full(101296,float(setting[5:]))
    return assign(setting)


def job(case,records,setting,clean):
    links = inputs(case,records,mapping(setting),clean)
    return prepare(case['x'],case['y'],links,**BUDGET)


def ranks(rows):
    scores = judge(rows)
    optimistic,pessimistic = [],[]
    for x in sorted({r['x'] for r in rows}):
        group = [r for r in rows if r['x']==x and r['score'] is not None]
        p = next((round(r['score'],8) for r in group if r['label']),None)
        optimistic.append(1/(1+sum(round(r['score'],8)>p for r in group)) if p is not None else 0)
        pessimistic.append(1/sum(round(r['score'],8)>=p for r in group) if p is not None else 0)
    scores.update(optimistic=mean(optimistic),pessimistic=mean(pessimistic))
    for kind in ('hard','negative'):
        scores[kind] = sum(r['kind']==kind and r['score'] is not None and r['score']>=.5 for r in rows)
    return scores


def design():
    for setting in schedules()[:16]:
        for stage in ('cap128','ranking'):
            for clean in (False,True):
                yield ('fixed',setting,stage,clean)
    for setting in [s for s in schedules() if s.startswith('fixed-')]+[f'conf-{c}' for c in CONF]:
        yield ('focus',setting,'cap128',False)
    for setting in ('S2-0','S3-0'):
        yield ('rerank',setting,'cap128',False)


def cases(root,config):
    policy,setting,stage,clean = config
    name = stage+('-rank'+setting[-1] if policy=='rerank' else '')
    return [r for r in study.table(root,name) if r.get('kind')!='unknown']


def source(root):
    return {r['i']:r for r in read_rows(root/'plan/source.gz')}


def label(config):
    policy,setting,stage,clean = config
    return f'{policy}_{setting}_{stage}_'+('filtered' if clean else 'R1')


def execute(root,records,config,w=None,pilot=False):
    policy,setting,stage,clean = config
    dest = root/'finalization/results'
    name = label(config)
    trials = [r for r in cases(root,config) if r['class_selected' if clean else 'selected']]
    if pilot:
        name = 'pilot_'+name
        trials = sorted(trials,key=lambda r:len(r['ids']))[::30]
    out = {}
    manifest = digest((root/'finalization/manifest.json').read_bytes())
    for off in range(0,len(trials),40):
        part = trials[off:off+40]
        jobs = [job(r,records,setting,clean) for r in part]
        ids = [r['id'] for r in part]
        fp = digest(study.encode([manifest,name,jobs]).encode())
        if not pilot and config==('fixed','S0','cap128',False):
            # Prior expanded S0 used this exact tuple, original order and unfiltered plan.
            key = f'expanded_q128-s96-original_{off:04}'
            previous = digest((root/'followup/matrix.json').read_bytes())
            oldfp = digest(study.encode([previous,key,list(range(off,off+len(ids))),'',256,False]).encode())
            rows = cached(root/f'followup/results/{key}.gz',oldfp,ids)
        else:
            def compute():
                rows = w.run(jobs)
                for i,r,j in zip(ids,rows,jobs,strict=True):
                    trace = r['trace']
                    r.update(id=i,pruned=trace.count('(Prune 128)'),evicted=trace.count('(Prune 256)'),
                             remaining=int(re.search(r'\(Remaining (\d+)\)',trace)[1]),
                             rss=w.stats['rss'],evidence=[e[0] for e in j['links']])
                return rows
            rows = cached(dest/f'native_{name}_{off}.gz',fp,ids,compute if w else None)
        for row,j in zip(rows,jobs,strict=True):
            if row['evidence']!=[e[0] for e in j['links']] or row['goal']!=j['names'][j['y']]:
                raise ValueError('evidence mismatch')
            out[row['id']] = row
    return out


def run_grid(root,pilot=False):
    records = source(root)
    configs = list(design())
    if pilot:
        configs = [('fixed',s,'cap128',False) for s in PILOT]
    start = monotonic()
    with ExitStack() as stack:
        workers = [stack.enter_context(traced_worker()) for _ in range(4)]
        pool = stack.enter_context(ThreadPoolExecutor(4))
        def run(slot):
            for c in configs[slot::4]:
                data = execute(root,records,c,workers[slot],pilot)
                print(label(c),len(data),sum(bool(r['valid']) for r in data.values()),
                      sum(r['status']=='answer' and r['score']>=.5 for r in data.values()),
                      round(monotonic()-start,2),flush=True)
        list(pool.map(run,range(4)))


def memory(root,verify=False):
    """Independent loaded parent and single fresh child RSS, without double-counting shared pages."""
    import threading
    import psutil
    from ..controls.engines import Worker
    records = source(root)
    trials = study.table(root,'cap128')
    jobs = [job(r,records,'S0',False) for r in trials]
    data = []
    for rep in range(3):
        for expanded in ([False,True] if rep%2==0 else [True,False]):
            arm = 'expanded' if expanded else 'default'
            path = root/f'finalization/results/memory_{rep}_{arm}.gz'
            batch = jobs if expanded else [dict(j,tasks=10,steps=12,beliefs=100) for j in jobs]
            def measure():
                with Worker('PLN') as w:
                    initial = w.watch.memory_info().rss
                    peak = [initial,0]
                    times = []
                    stop = threading.Event()
                    def sample():
                        while not stop.is_set():
                            times.append(monotonic())
                            peak[0] = max(peak[0],w.watch.memory_info().rss)
                            for child in w.watch.children():
                                try:
                                    peak[1] = max(peak[1],child.memory_info().rss)
                                except psutil.NoSuchProcess:
                                    pass
                            stop.wait(.001)
                    thread = threading.Thread(target=sample)
                    thread.start()
                    try:
                        proofs = sum(bool(w.run([j])[0]['valid']) for j in batch)
                    finally:
                        stop.set()
                        thread.join()
                    return [dict(id=path.stem,status='measured',arm=arm,rep=rep,n=len(batch),
                                 proofs=proofs,startup_s=w.load,initial=initial,parent_peak=peak[0],
                                 child_peak=peak[1],peak=max(peak),increment=max(peak)-initial,
                                 end=w.watch.memory_info().rss,samples=len(times),
                                 hz=(len(times)-1)/(times[-1]-times[0]))]
            row, = cached(path,digest(study.encode([path.stem,batch]).encode()),[path.stem],
                          None if verify else measure)
            data.append(row)
            print(row,flush=True)
    if not verify:
        write(root/'finalization/analysis/memory.csv',data)
    return data
