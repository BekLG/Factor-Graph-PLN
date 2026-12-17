"""One probability for state 1 per requested target, in request order."""
from math import exp, fsum, log
from random import Random
from time import perf_counter

from audit import enumerate_joint, render
from fgscale.residual import Residual
from fgscale.sparse import LogGraph
from .cases import make
from .workloads import PHASES, MODES, targets, timed, native

SWEEPS, RATE, TOL, DRAWS = 150, .8, 1e-9, 256


def oracle(data):
    nodes = data['nodes']
    if len(nodes) <= 8:
        z, beliefs = enumerate_joint(data['fs'])
        return dict(source='enumeration',p=[beliefs[x][1] for x in nodes],logz=log(z))
    if (len(data['fs']) == len(nodes) and
            [(x,y) for x,y,_ in data['edges']] == list(zip(nodes,nodes[1:]))):
        ps = [data['prior']]
        for _,_,s in data['edges']:
            ps.append(ps[-1]*s+(1-ps[-1])*.02)
        return dict(source='chain',p=ps,logz=0.)
    raise ValueError('no exact reference for this design')


def importance(data, goals, seed):
    # Uniform independent proposal. Use log weights and record abstentions.
    rng = Random(seed)
    graph = LogGraph(data['fs'])
    samples = []
    reads = 0
    for _ in range(DRAWS):
        state = {x:rng.randrange(n) for x,n in graph.sizes.items()}
        weight = 0.
        for _,axes,table in data['fs']:
            reads += 1
            for x,_ in axes:
                table = table[state[x]]
            if not table:
                weight = float('-inf')
                break
            weight += log(table)
        if weight != float('-inf'):
            samples.append((state,weight))
    if not samples:
        return dict(status='Abstain',p=[None]*len(goals),ess=0,reads=reads)
    peak = max(w for _,w in samples)
    ws = [exp(w-peak) for _,w in samples]
    total = fsum(ws)
    p = [fsum(w for (s,_),w in zip(samples,ws) if s[x]==1)/total for x in goals]
    logz = peak+log(total/DRAWS)+fsum(log(n) for n in graph.sizes.values())
    return dict(status='Estimate',p=p,logz=logz,reads=reads,ess=total**2/fsum(w*w for w in ws))


def numerical(config, seed, workload, variants=None):
    rows = []
    for name,async_mode,rate,reuse in variants or (
            ('sync',False,RATE,False),('residual',True,RATE,True),
            ('importance',False,None,False)):
        graph = None
        for phase in PHASES:
            data = make(config,seed,phase=='update')
            goals = targets(data['nodes'],workload)
            start = perf_counter()
            if name == 'importance':
                row = importance(data,goals,seed+12345)
            else:
                if not reuse or graph is None:
                    graph = (Residual if async_mode else LogGraph)(data['fs'])
                elif phase == 'update':
                    graph.replace(0,data['fs'][0][2])
                graph.reads = 0
                out = (graph.run(SWEEPS*len(graph.edges),TOL,rate,8) if async_mode
                       else graph.solve(SWEEPS,TOL,rate))
                _,status,k,residual,beliefs = out
                lookup = {x:v[1] for _,x,v in beliefs}
                row = dict(status=status,p=[lookup[x] for x in goals],residual=residual,
                           reads=graph.reads,updates=k if async_mode else k*len(graph.edges))
            row.update(ms=1000*(perf_counter()-start),method=name,phase=phase)
            rows.append(row)
    return rows


def petta(execute, data, workload):
    """Batch process startup outside timing. Every input is a fresh agenda or hybrid solve."""
    jobs, exprs, goalsets = [], [], []
    for d in data:
        goals = targets(d['nodes'],workload)
        goalsets.append(goals)
        exprs.append(f"(Hybrid.run {render(d['fs'])} {render(goals)} 72 {SWEEPS})")
        if d['native']:
            jobs.extend((d['prior'],d['edges'],goals,m) for m in MODES)
    native_rows = iter(native(execute,jobs) if jobs else [])
    rows = []
    for d,goals,(ms,answer) in zip(data,goalsets,timed(execute,exprs,True)):
        if d['native']:
            for mode in MODES:
                rows.append(dict(next(native_rows),method='pln_'+mode))
        (result,) = answer
        route,status = result[:2]
        row = dict(ms=ms,method='hybrid',route=route,status=status)
        if status == 'Exact':
            row['logz'] = result[2]
        elif status == 'Approximate':
            row.update(status=result[2],residual=result[4])
        elif route == 'OverBudget' or status == 'Unsupported':
            rows.append(dict(row,status='Abstain',p=[None]*len(goals)))
            continue
        else:
            raise ValueError(result)
        beliefs = {x:v[1] for _,x,v in result[-1]}
        row['p'] = [beliefs[x] for x in goals]
        rows.append(row)
    return rows
