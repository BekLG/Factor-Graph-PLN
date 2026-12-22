"""Secondary controls on the same ConceptNet queries and prefix indexes."""
from statistics import median
from time import perf_counter

from fgscale.residual import Residual


def restore(x, y, edges, added, warm_first=True):
    """Restore one implication in a fixed topology and compare with a fresh solve."""
    factors = [['Factor', [[x,2]], [0.,1.]]]
    changed = None
    for i,_,a,b,c in edges:
        if i == added:
            changed = len(factors)
        p = (1+c)/2
        factors.append(['Factor', [[a,2],[b,2]], [[.98,.02],[1-p,p]]])
    if changed is None:
        raise ValueError('missing update edge')
    initial = factors.copy()
    initial[changed] = ['Factor', factors[changed][1], [[1.,1.],[1.,1.]]]
    cache = Residual(initial)

    def solve(graph):
        _,status,writes,_,beliefs = graph.run(150*len(graph.edges),1e-9,.8,8)
        if status != 'Converged':
            raise ValueError(status)
        return writes, next(v[1] for _,name,v in beliefs if name==y)

    row = dict(added=added, before_p=solve(cache)[1])
    for arm in (('warm','cold') if warm_first else ('cold','warm')):
        start = perf_counter()
        if arm == 'warm':
            cache.replace(changed, factors[changed][2])
            graph = cache
        else:
            graph = Residual(factors)
        writes, p = solve(graph)
        row.update({arm+'_ms':1000*(perf_counter()-start),arm+'_writes':writes,arm+'_p':p})
    return row


def controls(facts, held, rows):
    from .conceptnet import index, retrieve
    graph = index(facts, held)
    lookup = {e[0]:e for e in facts}
    coverage = {}
    for cap in (4,8,16,32,64):
        coverage[cap] = sum(any(e[3]==r['y'] for e in retrieve(graph,r['x'],cap))
                            for r in rows)
    trials = []
    for r in rows:
        if r['anchor'] and r['selected']:
            edges = [lookup[i] for i in r['edges']]
            added = next(e[0] for e in edges if e[3]==r['y'])
            t = restore(r['x'],r['y'],edges,added,len(trials)%2==0)
            t.update(x=r['x'],y=r['y'])
            trials.append(t)
    return dict(coverage=coverage, trials=trials,
                medians={key:median(t[key] for t in trials)
                         for key in ('cold_ms','warm_ms','cold_writes','warm_writes')})


def supplement(folder, ordered, held, sizes):
    import gzip
    import json
    report = {}
    for n in sizes:
        with gzip.open(folder/f'{n}.json.gz','rt') as f:
            recorded = json.load(f)
        data = controls(ordered[:n],held,recorded['rows'])
        if data['coverage'][8] != recorded['summary']['retrieved']:
            raise ValueError('retrieval mismatch')
        report[n] = data
    with gzip.open(folder/'controls.json.gz','wt') as f:
        json.dump(report,f)
