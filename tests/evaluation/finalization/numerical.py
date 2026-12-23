"""Recover exact input tables by (shard, trial), and audit the two decision comparisons."""
from collections import defaultdict
from itertools import groupby
import json
from math import isclose
from time import monotonic

from ..controls.analysis import write
from ..controls.design import read_rows,digest
from ..controls.report import load
from ..controls.study import encode
from .reference import compare, exact, summarize


def key(row):
    return row['shard'],row['id']


def grouped(rows,fields):
    def group(r):
        return tuple(r[f] for f in fields)
    return [dict(zip(fields,k),**summarize(list(g))) for k,g in
            groupby(sorted(rows,key=group),key=group)]


def historical(root):
    from audit import enumerate_joint
    d = root/'finalization'
    start = monotonic()
    old = root/'followup/analysis'
    refs = {key(r):r for r in load(old/'worlds.csv')}
    models = {}
    for f in sorted((root/'followup/results').glob('bp_*_150_0.8.gz')):
        for row in read_rows(f):
            shard,identifier = row['id'].split('/',1)
            raw, = [v for v in read_rows(root/f'extensions/{shard}.gz') if v['id']==identifier]
            target = identifier.split('/')[2]
            goal = raw['names'][target]
            fs = row['tables']
            if raw['raw']!=row['raw'] or raw['scopes']!=[[x for x,_ in s] for _,s,_ in fs]:
                raise ValueError('model drift')
            result = exact(fs,goal)
            k = (shard,identifier)
            ref = refs[k]
            if (not isclose(result['float_z'],float(ref['z']),rel_tol=1e-11)
                    or bool(ref['marginal'])!=result['exact_defined']
                    or (ref['marginal'] and abs(float(ref['marginal'])-result['exact_probability'])>1e-11)):
                raise ValueError('old enumeration mismatch')
            models[k] = dict(id=identifier,shard=shard,goal=goal,fs=fs,links=raw['links'],
                             names=raw['names'],baseline=raw['score'],**result)
    if len(models)!=len(refs):
        raise ValueError('incomplete model join')
    print('exact pilot',len(models),monotonic()-start,flush=True)
    raw_scores = {}
    for f in (root/'followup/results').glob('bp_*.gz'):
        _,arm,limit,rate = f.stem.split('_')
        for a in read_rows(f):
            raw_scores[arm,limit,rate,a['id']] = a
    rows = []
    for r in load(old/'sweeps.csv'):
        if r['schedule']=='synchronous':
            a = raw_scores[r['arm'],r['limit'],r['rate'],'/'.join(key(r))]
            if r['state']!=a['raw'][0] or (float(r['score']) if r['score'] else None)!=a['score']:
                raise ValueError('sweep mismatch')
        m = models[key(r)]
        if m['baseline']!=float(r['last']):
            raise ValueError('baseline mismatch')
        m.update({k:r[k] for k in ('arm','rep','setting','cycles')})
        fields = compare(m['baseline'],'Limit',float(r['score']) if r['score'] else None,
                         r['state'],m['exact_probability'])
        if r['crossed'] and fields['crossed_baseline_threshold']!=(r['crossed']=='True'):
            raise ValueError('crossing mismatch')
        rows.append(dict(r,**fields))
    for k,m in models.items():
        group = [r for r in rows if key(r)==k]
        if len({(r['schedule'],r['limit'],r['rate']) for r in group})!=5 or len(group)!=5:
            raise ValueError('unpaired schedules')
        m['critical'] = not m['exact_defined'] or any(r['disagrees_with_exact_decision'] for r in group)
        if m['critical']:
            z,vec = enumerate_joint(m['fs'])
            if str(z)!=m['rational_z'] or (vec and vec[m['goal']][1]!=m['exact_probability']):
                raise ValueError('rational enumeration mismatch')
    (d/'results/selected.json').write_text(encode(list(models.values())))
    write(d/'analysis/selected.csv',rows)
    for suffix,extra in [('',[]),('_mapping',['arm']),('_detail',['arm','rep','setting'])]:
        write(d/f'analysis/selected_summary{suffix}.csv',grouped(rows,['schedule','limit','rate',*extra]))
    print('critical',[(m['id'],m['supported'],m['exact_probability']) for m in models.values()
                      if m['critical']],flush=True)
    return models


def shape(scopes,goal):
    return encode([goal,sorted(scopes)])


def population(root,models):
    """All physical limits, same directed query topologies and separate S0 controls."""
    from ..controls import study
    from ..controls.engines import prepare,wire
    from .solver import Host
    from .reference import enumerate_support
    wanted = {shape([[x for x,_ in axes] for _,axes,_ in m['fs']],m['goal'])
              for m in models.values() if m['critical'] and m['exact_defined']}
    counts = defaultdict(int)
    prop = {r['i'] for r in read_rows(root/'plan/source.gz') if r['kind']=='HasProperty'}
    cfg = json.loads((root/'matrix.json').read_text())
    unique,appearances = {},[]
    started = monotonic()
    with Host() as host:
        for shard,c,ids in study.shards(cfg):
            if c['stage']!='paths' or c['arm'] not in ('Jeffreys','Plugin'):
                continue
            for i,r in zip(ids,read_rows(root/f'extensions/{shard}.gz'),strict=True):
                case = study.table(root,c['name'])[i]
                name = r['names'][case['y']]
                scopes = r['scopes']
                nodes = {x for axes in scopes for x in axes}
                rank = sum(len(s)-1 for s in scopes)-len(nodes)+1
                if r['status']=='nonconvergence':
                    group = 'limits'
                elif shape(scopes,name) in wanted:
                    group = 'same_structure'
                elif (c['setting']=='S0' and c['rep']=='R1' and case['kind']=='clean'
                      and r['status']=='answer' and counts[c['arm'],rank>0]<12):
                    group = 'cyclic' if rank else 'tree'
                    counts[c['arm'],rank>0] += 1
                else:
                    continue
                j = prepare(case['x'],case['y'],r['links'],c['rep']=='R2')
                q = wire(c['arm'],j,0)
                if j['names']!=r['names'] or r['id']!=case['id'] or q['goal']!=name:
                    raise ValueError('query mismatch')
                fs = host.request(op='compile',mode=c['arm'],kb=q['kb'])
                if scopes!=[[x for x,_ in s] for _,s,_ in fs] or fs[0]!=['Factor',[['X0',2]],[0,1]]:
                    raise ValueError('incorrect projection')
                k = (shard,r['id'])
                if k in models and fs!=models[k]['fs']:
                    raise ValueError('serialized factors changed')
                uid = digest(encode([name,sorted(fs,key=encode)]).encode())
                meta = dict(shard=shard,id=r['id'],model=uid,group=group,arm=c['arm'],rep=c['rep'],
                            setting=c['setting'],cycles=rank,
                            copied=c['rep']=='R1' and not any((i-1)%101295+1 in prop for i in case['ids']),score=r['score'],state=r['raw'][0])
                appearances.append(meta)
                if uid not in unique:
                    unique[uid] = dict(meta,fs=fs,goal=name,names=r['names'],links=r['links'],**exact(fs,name))
    if {key(m) for m in appearances if m['group']=='limits'}!={key(m) for m in load(
            root/'followup/analysis/limits.csv')}:
        raise ValueError('limit inventory')
    d = root/'finalization'
    (d/'results/models.json').write_text(encode(unique))
    write(d/'analysis/population.csv',[dict(r,**compare(r['score'],r['state'],r['score'],r['state'],
          unique[r['model']]['exact_probability'])) for r in appearances])
    print('physical rows',len(appearances),'models',len(unique),'seconds',monotonic()-started,flush=True)
    return unique


def controls(root,models,verify=False):
    """Diagnose repeated fixed points and compare schedules on distinct models."""
    from concurrent.futures import ThreadPoolExecutor
    from contextlib import ExitStack
    from ..controls.assurance import cached
    from .solver import Host,solve
    d = root/'finalization'
    unique = json.loads((d/'results/models.json').read_text())
    todo = []
    for uid,m in unique.items():
        for schedule in ('synchronous','residual'):
            todo.append(('population',uid,m,schedule,600,.8,1e-9,.5))
    for m in models.values():
        if m['critical'] and m['exact_defined']:
            for schedule in ('synchronous','residual'):
                for rate in (.2,.5,.8,1.):
                    for limit in (150,600,2000):
                        for tol in (1e-9,1e-12):
                            for init in (.5,.2,.8):
                                todo.append(('grid',m['shard'],m,schedule,limit,rate,tol,init))
    print('solver plan',len(todo),flush=True)
    start = monotonic()
    def slot(worker):
        out = []
        with ExitStack() as stack:
            hosts = {}
            for i in range(worker,len(todo),4):
                pop,uid,m,schedule,limit,rate,tol,init = todo[i]
                config = dict(population=pop,uid=uid,schedule=schedule,limit=limit,rate=rate,
                              tolerance=tol,initial=init)
                fp = digest(encode([config,m['fs'],m['goal']]).encode())
                def compute():
                    if schedule=='synchronous' and init not in hosts:
                        hosts[init] = stack.enter_context(Host(init))
                    result = solve(hosts.get(init),m['fs'],m['goal'],schedule,limit,rate,tol,init)
                    return [dict(result,id=fp)]
                r, = cached(d/f'results/bp_{fp}.gz',fp,[fp],None if verify else compute)
                result = compare(m.get('baseline',m.get('score')),m.get('state','Limit'),
                                 r['score'],r['status'],m['exact_probability'])
                out.append(dict(config,shard=m['shard'],id=m['id'],arm=m['arm'],cycles=m['cycles'],
                                iterations=r.get('iterations'),delta=r.get('delta'),
                                post_residual=r.get('post_residual'),fingerprint=fp,**result))
                if worker==0 and len(out)%20==0:
                    print('worker 0',len(out),'/',len(todo[::4]),'seconds',round(monotonic()-start,1),flush=True)
        return out
    with ThreadPoolExecutor(4) as pool:
        rows = [r for block in pool.map(slot,range(4)) for r in block]
    for name in ('grid','population'):
        selected = [r for r in rows if r['population']==name]
        write(d/f'analysis/{name}_solvers.csv',selected)
        if name=='population':
            write(d/'analysis/model_summary.csv',grouped(selected,['schedule']))
    print('complete',len(rows),monotonic()-start,flush=True)
    return rows
