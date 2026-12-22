"""Issue 3: progressively larger indexes, shared bounded two-hop retrieval."""
from collections import defaultdict, Counter
from hashlib import sha256
from pathlib import Path
from random import Random
from statistics import median
from time import perf_counter
import gzip
import json
import resource
import sys
import tracemalloc

from .workloads import timed

SHA = '907183e6f4634e0c6483f9bbffe14687c95d250393a392daf2625e3aafa1235c'
SIZES = (1000, 5000, 10000, 25000, 50000, 101295)
CAP = 8
DEADLINE = 100


def read(path):
    data = path.read_bytes()
    if sha256(data).hexdigest() != SHA:
        raise ValueError('Unexpected ConceptNet input SHA-256')
    for i, line in enumerate(data.decode().splitlines(), 1):
        _, _, rel, x, y, tag, s, c = line.replace('(', ' ').replace(')', ' ').split()
        if tag != 'STV' or float(s) != 1 or not 0 <= float(c) <= 1:
            raise ValueError(line)
        yield i, rel, x, y, float(c)


def split(facts):
    out, inc = defaultdict(set), defaultdict(set)
    for _, rel, x, y, _ in facts:
        if rel == 'IsA':
            out[x].add(y)
            inc[y].add(x)
    held = {(x,y) for x in out for y in out[x]
            if x != y and (out[x] & inc[y]) - {x,y}}
    for x,y in held:
        out[x].remove(y)
        inc[y].remove(x)
    goals = {}
    for x,y in sorted(held):
        via = sorted((out[x] & inc[y]) - {x,y})
        if via:
            goals[x,y] = via
    return held, goals


def index(facts, held):
    graph = {}
    for row in facts:
        _, rel, x, y, _ = row
        if rel != 'IsA' or (x,y) not in held:
            graph.setdefault((rel,x), {})[y] = row
    return graph


def retrieve(graph, source, cap=CAP):
    # No target information. Rank the source's first- and second-hop links
    # separately, retaining a complete path to every selected destination.
    def outgoing(x):
        return graph.get(('IsA', x), {}).values()
    def rank(e):
        return -e[4], e[0]
    first = sorted((e for e in outgoing(source) if e[3] != source), key=rank)[:cap]
    second = [e for f in first for e in outgoing(f[3]) if e[3] not in (source, f[3])]
    return first + sorted(second, key=rank)[:cap-len(first)]


def measure(execute, jobs):
    queries, graphs, targets = [], [], []
    for x,y,edges in jobs:
        ids = {x:'X0'}
        kb = ['(Sentence (X0 (stv 1.0 1.0)) (0))']
        for i, _, a, b, c in edges:
            ids.setdefault(b, 'X'+str(len(ids)))
            kb.append(f'(Sentence ((Implication {ids[a]} {ids[b]}) (stv 1.0 {c})) ({i}))')
        facts = '('+' '.join(kb)+')'
        targets.append(ids[y])
        queries.append(f'(PLN.Query {facts} {ids[y]} 12 10 100)')
        graphs.append(f'(BP.run (STV.compile {facts} Jeffreys) 150 0.000000001 0.8)')
    native = timed(execute, queries, False)
    bp = timed(execute, graphs, True)
    rows = []
    for (t,proof),(u,result),goal in zip(native,bp,targets):
        value = next(b[2][1] for b in result[4] if b[1] == goal)
        rows.append(dict(pln=proof, pln_ms=t, bp=value, bp_ms=u,
                         bp_status=result[1], sweeps=result[2]))
    return rows


def exact(x, y, edges):
    # Condition on X=1; enumerate at most 2**CAP assignments.
    from itertools import product
    nodes = sorted({e[3] for e in edges})
    mass = [0., 0.]
    for bits in product((0,1), repeat=len(nodes)):
        state = dict(zip(nodes, bits))
        state[x] = 1
        w = 1.
        for _,_,a,b,c in edges:
            p = (1+c)/2 if state[a] else .02
            w *= p if state[b] else 1-p
        mass[state[y]] += w
    return mass[1]/sum(mass)


def plan(facts):
    held, goals = split(facts)
    rng = Random(1977)
    anchors = []
    for multi in (False, True):
        anchors.extend(rng.sample([q for q,v in goals.items() if (len(v)>1)==multi], 15))
    required = set()
    for x,y in anchors:
        for m in goals[x,y]:
            required.update([(x,m),(m,y)])
    def needed(e):
        return e[1]=='IsA' and (e[2],e[3]) in required
    prefix = [e for e in facts if needed(e)]
    other = [e for e in facts if not needed(e)]
    rng.shuffle(other)
    return held, goals, anchors, prefix+other


def elapsed(start):
    return (perf_counter()-start)*1000


def stage(execute, facts, held, goals, anchors):
    start = perf_counter()
    graph = index(facts, held)
    build = elapsed(start)
    # Trace a separate build so instrumentation cannot inflate build latency.
    tracemalloc.start()
    copy = index(facts, held)
    size = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    del copy
    isa = lambda x: graph.get(('IsA', x), {})
    updates = []
    for x,y in anchors:
        m = goals[x,y][0]
        e = isa(m).pop(y)
        before = retrieve(graph,x)
        start = perf_counter()
        isa(m)[y] = e
        after = retrieve(graph,x)
        cost = elapsed(start)
        updates.append(dict(x=x,y=y,added=e[0],before=[r[0] for r in before],
                            after=[r[0] for r in after],update_ms=cost))
    # Check restored state against a fresh build, including retrieval order.
    fresh = index(facts,held)
    if graph != fresh or any(retrieve(fresh,x)!=retrieve(graph,x) for x,y in anchors):
        raise ValueError('incremental index mismatch')
    del fresh
    rows, jobs = [], []
    for (x,y),via in goals.items():
        start = perf_counter()
        edges = retrieve(graph,x)
        lookup = elapsed(start)
        mids = [m for m in via if m in isa(x) and y in isa(m)]
        selected = [e for e in edges if e[3]==y]
        row = dict(x=x,y=y,anchor=(x,y) in anchors,paths=len(mids),selected=len(selected),
                   lookup_ms=lookup,edges=[e[0] for e in edges])
        if selected:
            if y in isa(x) or not mids:
                raise ValueError('invalid holdout')
            row['exact'] = exact(x,y,edges)
            jobs.append((row,(x,y,edges)))
        rows.append(row)
    for i in range(0,len(jobs),40):
        batch = jobs[i:i+40]
        results = measure(execute,[job for _,job in batch])
        for ((row,_),result) in zip(batch,results):
            row.update(result)
            for arm in ('pln','bp'):
                row[arm+'_ok'] = (row['lookup_ms']+row[arm+'_ms'] <= DEADLINE and
                    (bool(row['pln']) if arm=='pln' else row['bp_status']=='Converged' and row['bp']>=.5))
    summary = dict(size=len(facts), indexed=sum(map(len,graph.values())), build_ms=build,
                   index_bytes=size, reachable=sum(bool(r['paths']) for r in rows),
                   retrieved=len(jobs), multiple=sum(r['selected']>1 for r in rows),
                   update_ms=median(u['update_ms'] for u in updates),
                   changed=sum(u['before']!=u['after'] for u in updates),
                   child_peak_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss /
                   (1024 if sys.platform=='darwin' else 1))
    for arm in ('pln','bp'):
        times = sorted(r['lookup_ms']+r[arm+'_ms'] for r,_ in jobs)
        summary[arm+'_hits'] = sum(r[arm+'_ok'] for r,_ in jobs)
        summary[arm+'_ms'] = median(times)
        summary[arm+'_p95'] = times[(95*len(times)-1)//100]
    return dict(summary=summary, rows=rows, updates=updates)


def collect(execute, path, folder):
    import csv
    facts = list(read(path))
    held, goals, anchors, ordered = plan(facts)
    if (len(facts),len(held),len(goals)) != (101295,1415,1200):
        raise ValueError('unexpected split')
    folder.mkdir(parents=True,exist_ok=True)
    manifest = dict(sha256=SHA, seed=1977, anchors=anchors, cap=CAP, deadline_ms=DEADLINE,
                    sizes=SIZES, held=len(held), goals=len(goals), relations=Counter(e[1] for e in facts))
    (folder/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    with (folder/'summary.csv').open('w',newline='') as f:
        for n in SIZES:
            print('Starting',n,flush=True)
            data = stage(execute,ordered[:n],held,goals,anchors)
            with gzip.open(folder/f'{n}.json.gz','wt') as out:
                json.dump(data,out)
            row = data['summary']
            if n==SIZES[0]:
                writer = csv.DictWriter(f,fieldnames=list(row),lineterminator='\n')
                writer.writeheader()
            writer.writerow(row)
            f.flush()
            print(row,flush=True)
    from .conceptnet_updates import supplement
    supplement(folder,ordered,held,SIZES)
