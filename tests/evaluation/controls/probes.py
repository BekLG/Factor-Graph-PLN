"""Authored controls and follow-up sweeps. No changes to production defaults."""
import gzip
import json
import os
import subprocess
import sys

import run
from reference import parse
from fgscale import asynchronous
from ..translation import reject
from .analysis import write
from .assurance import cached
from .design import digest, read_rows
from .engines import Worker, prepare, validate, wire
from .diagnostics import transaction
from .pilot import ARMS
from .report import load
from .search import witness
from .study import encode


def inheritance():
    kb = ('((Sentence ((Inheritance X0 X1) (stv 0.8 0.9)) (1)) '
          '(Sentence ((Inheritance X1 X2) (stv 0.7 0.85)) (2)))')
    results = []
    for a,b,c in [(.2,.4,.5),(.3,.5,.6),(.25,.4,.4),(.2,None,.5)]:
        definitions = [f'(= (STV X{i}) (stv {p} 0.6))'
                       for i,p in enumerate([a,b,c]) if p is not None]
        query = f'!(println! (Result (PLN.Query {kb} (Inheritance X0 X2) 12 10 100)))'
        proc = subprocess.run(['swipl','-q','-s',run.ROOT/'vendor/PeTTa/src/metta.pl','-g',
            "assertz(working_dir('.')),read_string(user_input,_,S),process_metta_string(S,_),halt",
            '--','-s'],text=True,capture_output=True,check=True,
            input='\n'.join([run.NATIVE,*definitions,query]))
        answer, = [parse(line)[1] for line in proc.stdout.splitlines() if line.startswith('(Result ')]
        expected = .8*.7+.2*(c-b*.7)/(1-b) if b is not None else None
        if b is None:
            if answer:
                raise ValueError('missing marginal')
            score = conf = stamps = None
        else:
            (_,score,conf),stamps = answer
            if (abs(score-expected)>1e-10 or abs(conf-.8*.7*.9*.85)>1e-10 or stamps!=[1,2]):
                raise ValueError('unexpected deduction')
        results.append(dict(a=a,b=b,c=c,score=score,confidence=conf,expected=expected,stamps=stamps))
    return results


def eligibility(rep,arm):
    if rep=='R2' and arm=='PLN':
        return reject('missing concept marginals')
    if rep=='R2':
        return dict(status='diagnostic' if arm=='Roman' else 'proxy',
                    reason='binary class composition' if arm=='Roman' else 'conditional projection')
    return dict(status='supported',reason='operational implication control')


def controls(exp):
    dest = exp.dest/'analysis'
    write(dest/'eligibility.csv',[dict(rep=r,arm=a,**eligibility(r,a))
          for r in ('R1','filtered','R2') for a in ARMS])
    write(dest/'inheritance.csv',inheritance())
    i = next(i for i in exp.ids if len(exp.links[i])==2)
    case = exp.cases[i]
    path = witness(case['x'],case['y'],exp.links[i])
    rows = []
    for arm in ARMS:
        jobs, expected = [],[]
        for strength,conf in [(1.,None),(.70,None),(.75,None),(1.,.2),(1.,.8)]:
            links = [[k,a,b,strength,conf if conf is not None else c] for k,a,b,_,c in path]
            p = 1.
            for step,(_,_,target,s,c) in enumerate(links,1):
                q = .5+c*(s-.5) if arm=='Jeffreys' else s
                p = p*q+(1-p)*.02
                jobs.append(prepare(case['x'],target,links[:step]))
                expected.append(dict(arm=arm,id=case['id'],step=step,links=links[:step],expected=p))
        with Worker(arm) as w:
            outputs = w.run(jobs)
        for r,out in zip(expected,outputs,strict=True):
            if out['status']!='answer' or abs(r['expected']-out['score'])>1e-8:
                raise ValueError((r,out))
            rows.append(dict(r,score=out['score'],confidence=out['confidence'],stamps=out['stamps']))
    write(dest/'steps.csv',rows)


def convergence(exp):
    limits = load(exp.dest/'analysis/limits.csv')
    results = []
    for arm in ('Plugin','Jeffreys'):
        population = sorted((r for r in limits if r['arm']==arm),
                            key=lambda r:(int(r['cycles']),int(r['links']),r['id'],r['shard']))
        chosen = [population[i*(len(population)-1)//11] for i in range(12)]
        jobs = []
        for r in chosen:
            source = next(a for a in read_rows(exp.root/f"extensions/{r['shard']}.gz") if a['id']==r['id'])
            _,x,y,*_ = r['id'].split('/')
            jobs.append(prepare(x,y,source['links'],r['rep']=='R2',debug=True))
        for limit,rate in [(150,.8),(600,.8),(600,.5),(600,1.)]:
            def compute():
                # Change only the BP.run argument binding of a private host.
                original = run.EXT
                token = '(BP.solve $fs $limit $tol $rate False)'
                if original.count(token)!=1:
                    raise ValueError('changed BP entry')
                try:
                    run.EXT = original.replace(token,f'(BP.solve $fs {limit} $tol {rate} False)')
                    with Worker(arm) as w:
                        outputs = []
                        for job in jobs:
                            request = wire(arm,job,0)
                            answer = transaction(w,[request])
                            if not answer:
                                outputs.append(dict(status='no_result',raw=['NoResult',None,None,None],
                                                    score=None))
                            else:
                                raw, = answer
                                outputs.append(validate(arm,job,request,raw))
                finally:
                    run.EXT = original
                return [dict(out,id=r['shard']+'/'+r['id']) for r,out in zip(chosen,outputs)]
            ids = [r['shard']+'/'+r['id'] for r in chosen]
            name = f'bp_{arm}_{limit}_{rate}'
            outputs = cached(exp.dest/f'results/{name}.gz',digest(encode([exp.fp,name,ids]).encode()),
                             ids,compute)
            if limit==150:
                baseline = outputs
            for row,j,out,orig in zip(chosen,jobs,outputs,baseline,strict=True):
                if limit==150 and (out['status']!='nonconvergence' or out['score']!=float(row['last'])):
                    raise ValueError('baseline BP disagreement')
                def record(schedule,state,n,score):
                    old = float(row['last'])
                    results.append(dict(row,schedule=schedule,limit=limit,rate=rate,state=state,
                        iterations=n,score=score,change=abs(score-old) if score is not None else None,
                        crossed=(score>=.5)!=(old>=.5) if score is not None else None))
                record('synchronous',*out['raw'][:2],out['score'])
                if (limit,rate)==(600,.8):
                    factors = orig['tables']
                    budget = limit*sum(len(f[1]) for f in factors)
                    result = asynchronous(factors,budget,1e-9,rate,8)
                    if result==['Unsupported']:
                        record('residual','Unsupported',None,None)
                        continue
                    _,state,n,_,beliefs = result
                    score = next(v[1] for _,x,v in beliefs if x==j['names'][j['y']])
                    record('residual',state,n,score)
    write(exp.dest/'analysis/sweeps.csv',results)


def residual_audit(exp):
    def indexed(path):
        with gzip.open(path,'rt') as f:
            return {(r['x'],r['y'],r['cap'],r['operation']):r for r in json.load(f)}
    old = indexed(exp.root/'base/results/budgets/changes.json.gz')
    observed = indexed(exp.root/'reproduction/budgets/changes.json.gz')
    for seed in (0,271):
        dest = exp.dest/'results'/f'hash{seed}'
        subprocess.run([sys.executable,'-B','run.py','changes',dest,'--dataset',
                        exp.root/'inputs/conceptnet_background.metta'],check=True,
                       cwd=run.ROOT,env=dict(os.environ,PYTHONHASHSEED=str(seed)))
        check = indexed(dest/'changes.json.gz')
        if check.keys()!=observed.keys() or any(
                v!=check[k][field] for k,row in observed.items() for field,v in row.items()
                if not field.endswith('_ms')):
            raise ValueError('hash sensitive')
    rows = []
    for k,a in old.items():
        b = observed[k]
        if a['edges']!=b['edges'] or a['extra']!=b['extra']:
            raise ValueError('changed graph order')
        for side in ('cold','warm'):
            w,p = side+'_writes',side+'_p'
            if a[w]!=b[w]:
                rows.append(dict(id=k,side=side,old=a[w],observed=b[w],delta=abs(a[p]-b[p]),
                                 crossing=(a[p]>=.5)!=(b[p]>=.5),hash_seed_equal=True))
    if len(rows)!=len(json.loads((exp.root/'analysis/reference.json').read_text())['differences']):
        raise ValueError('reference count mismatch')
    write(exp.dest/'analysis/writes.csv',rows)


def confidence(exp,execute=True):
    """Artificial fixed confidences. Keep retrieval, source strength and order fixed."""
    from concurrent.futures import ThreadPoolExecutor
    from contextlib import nullcontext
    from .analysis import interval

    def curve(arm):
        out = []
        with Worker(arm) if execute else nullcontext() as w:
            for c in (.2,.35,.4,.45,.6,.9):
                rows = []
                for off in range(0,len(exp.ids),40):
                    part = exp.ids[off:off+40]
                    jobs = [prepare(exp.cases[i]['x'],exp.cases[i]['y'],
                                    [[k,x,y,s,c] for k,x,y,s,_ in exp.links[i]]) for i in part]
                    ids = [exp.cases[i]['id'] for i in part]
                    name = f'confidence_{arm}_{c}_{off}'
                    def compute():
                        return [dict(r,id=key) for r,key in zip(w.run(jobs),ids,strict=True)]
                    rows.extend(cached(exp.dest/f'results/{name}.gz',
                        digest(encode([exp.fp,name,jobs]).encode()),ids,compute if execute else None))
                hits = [int(r['status']=='answer' and r['score']>=.5) for r in rows]
                out.append(dict(arm=arm,c=c,accepted=sum(hits),
                                answered=sum(r['status']=='answer' for r in rows),
                                nonconvergent=sum(r['status']=='nonconvergence' for r in rows),
                                **interval(hits,[r['x'] for r in exp.cases])))
                print(arm,c,out[-1],flush=True)
        return out
    with ThreadPoolExecutor(4) as pool:
        write(exp.dest/'analysis/confidence.csv',[r for group in pool.map(curve,ARMS) for r in group])


def exact_support(exp):
    """Enumerate the tiny diagnostic factor tables, retaining undefined ratios."""
    from itertools import product
    rows = []
    for f in sorted((exp.dest/'results').glob('bp_*_150_0.8.gz')):
        for r in read_rows(f):
            shard,identifier = r['id'].split('/',1)
            raw = next(v for v in read_rows(exp.root/f'extensions/{shard}.gz') if v['id']==identifier)
            goal = raw['names'][identifier.split('/')[2]]
            fs = r['tables']
            names = sorted({x for _,scope,_ in fs for x,_ in scope})
            if len(names)>18:
                raise ValueError('enumeration bound')
            mass = [0.,0.]
            for values in product((0,1),repeat=len(names)):
                assignment = dict(zip(names,values))
                weight = 1.
                for _,scope,table in fs:
                    for x,_ in scope:
                        table = table[assignment[x]]
                    weight *= table
                mass[assignment[goal]] += weight
            rows.append(dict(shard=shard,id=identifier,z=sum(mass),
                             marginal=mass[1]/sum(mass) if sum(mass) else None))
    write(exp.dest/'analysis/worlds.csv',rows)
