"""Pure trial construction. No adjudication fields are sent to workers."""
from collections import defaultdict
import numpy as np


def schedules():
    return (['S0'] + [f'S{i}-{k}' for i in (1, 2, 3) for k in range(5)]
            + [f'fixed-{k}' for k in (50, 60, 70, 75, 80, 90, 100)]
            + [f'{kind}-{k}' for kind in ('narrow', 'wide') for k in range(10)])


def assign(key):
    name, _, seed = key.partition('-')
    k = int(seed or 0)
    def draw(stream, lo, hi):
        return np.random.default_rng(stream).uniform(lo, hi, 101296)
    s = np.ones(101296)
    c = None
    if name in ('S2', 'S3'):
        c = draw([k, 2], .1, .99)
    if name in ('S1', 'S3'):
        s = draw([k, 1], .7 if name == 'S1' else 0., 1.)
    elif name == 'fixed':
        s.fill(k/100)
    elif name in ('narrow', 'wide'):
        s = draw(k, .4, .6) if name == 'narrow' else draw(k, 0., 1.)
    elif name not in ('S0','S2'):
        raise ValueError(key)
    return s, c


def audit_predicate(rel):
    if rel != 'IsA':
        raise ValueError(rel)
    return rel


def admit(x, y, links):
    graph = defaultdict(set)
    for _, a, b, *_ in links:
        graph[a].add(b)
    seen = {x}
    stack = [x]
    while stack:
        for b in graph[stack.pop()]:
            if b == y:
                return True
            if b not in seen:
                seen.add(b)
                stack.append(b)
    return False


import gzip
import hashlib
import json
from pathlib import Path
from random import Random
from time import perf_counter

from .. import budgets, conceptnet as cn, paths, ranking


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dump(path, rows):
    with gzip.open(path, 'wt', compresslevel=3) as f:
        for row in rows:
            print(json.dumps(row, separators=(',',':'), allow_nan=False), file=f)


def read_rows(path):
    with gzip.open(path, 'rt') as f:
        yield from map(json.loads, f)


def sources(directory):
    facts = list(cn.read(directory/'conceptnet_background.metta'))
    atoms = (directory/'conceptnet_background.metta').read_bytes().splitlines()
    records = (directory/'conceptnet_background.jsonl').read_bytes().splitlines()
    if digest((directory/'conceptnet_background.jsonl').read_bytes()) != (
            '3c539d1b2882e38722b57480c07b06cbea55529b87a68a10cc0dfc6471940f8f'):
        raise ValueError('unexpected JSONL')
    for (i,rel,x,y,c), line, text in zip(facts,atoms,records,strict=True):
        item = json.loads(text)
        if item['pln'] != [line.decode()]:
            raise ValueError(i)
        kind = rel
        if rel == 'IsA':
            if item['nl'] == f'{x} is {y}':
                kind = 'HasProperty'
            elif item['nl'] != f"{x.replace('_',' ')} is a kind of {y.replace('_',' ')}":
                raise ValueError(i)
        yield dict(i=i, rel=rel, x=x, y=y, c=c, s=1., kind=kind, tag=line.split()[1].decode(),
                   sha=digest(line))


def pilot_ids(rows):
    # Evenly spaced observations in degree, path multiplicity and size order.
    ordered = sorted(rows, key=lambda r:(r['multiple'],r['degree'],len(r['ids']),r['id']))
    return {ordered[i*len(ordered)//100]['pair'] for i in range(100)}


def traversal(graph, x, y, excluded):
    seen, todo = {x}, [x]
    while todo:
        for b,e in graph.get(('IsA',todo.pop()),{}).items():
            if e[0] in excluded:
                continue
            if b == y:
                return True
            if b not in seen:
                seen.add(b)
                todo.append(b)
    return False


def plan(directory, folder):
    folder.mkdir(exist_ok=True, parents=True)
    items = list(sources(directory))
    dump(folder/'source.gz',items)
    props = {r['i'] for r in items if r['kind']=='HasProperty'}
    facts = list(cn.read(directory/'conceptnet_background.metta'))
    held, goals, anchors, ordered = cn.plan(facts)
    by_pair = {(a,b):i for i,rel,a,b,_ in facts if rel=='IsA'}
    mask = {by_pair[q] for q in held}
    eligible = {q for q,via in goals.items() if by_pair[q] not in props and
                any(not {by_pair[q[0],m],by_pair[m,q[1]]} & props for m in via)}
    if (len(props),len(mask),len(eligible)) != (810,1415,1178):
        raise ValueError('unexpected split')
    meta = dict(mask=sorted(mask),anchors=anchors,properties=sorted(props),builds=[],maps={})
    for key in schedules():
        s,c = assign(key)
        meta['maps'][key] = digest(s.astype('<f8').tobytes() +
                                   (c.astype('<f8').tobytes() if c is not None else b''))
    def base(stage, x, y, suffix=''):
        pair = f'{x}/{y}'
        return dict(id=f'{stage}/{pair}{suffix}',pair=pair,stage=stage,x=x,y=y,
                    eligible=(x,y) in eligible,multiple=len(goals.get((x,y),()))>1)

    def build(rows, hidden, name):
        start = perf_counter()
        graph = cn.index(rows,held|hidden)
        meta['builds'].append(dict(name=name,ms=cn.elapsed(start),indexed=sum(map(len,graph.values()))))
        return graph

    def retrieve(graph, cap, r):
        x,y = r['x'],r['y']
        start = perf_counter()
        edges = cn.retrieve(graph,x,cap)
        r.update(ids=[e[0] for e in edges],lookup_ms=cn.elapsed(start),cap=cap,
                 degree=len(graph.get(('IsA',x),{})))
        if mask.intersection(r['ids']):
            raise ValueError('leaked target')
        for prefix,exclude in [('',set()),('class_',props)]:
            kept = [e for e in edges if e[0] not in exclude]
            start = perf_counter()
            first = {a[3] for a in kept if a[2]==x}
            two = sum(e[2] in first and e[3]==y for e in kept)
            r[prefix+'join_ms'] = cn.elapsed(start)
            r[prefix+'two'] = two
            start = perf_counter()
            r[prefix+'selected'] = selected(x,y,kept)
            r[prefix+'walk_ms'] = cn.elapsed(start)
            start = perf_counter()
            r[prefix+'reachable'] = traversal(graph,x,y,exclude)
            r[prefix+'ceiling_ms'] = cn.elapsed(start)
        return r

    def stages():
        for n in cn.SIZES:
            yield 'prefix'+str(n),ordered[:n],8
        for cap in budgets.CAPS:
            yield 'cap'+str(cap),facts,cap
        yield 'ranking',facts,128

    gold = [r for r,_ in ranking.cases(facts,ranking.GOLD)]
    hidden = {(r['x'],r['y']) for r in gold if r['label']==1}
    for stage,rows,cap in stages():
        rank = stage == 'ranking'
        queries = ([dict(base(stage,r['x'],r['y']),kind=r['kind'],label=r['label'],sense=r['sense'])
                    for r in gold] if rank else [base(stage,x,y) for x,y in goals])
        for seed in [None,*range(5)]:
            name = stage if seed is None else f'{stage}-rank{seed}'
            if seed is None:
                assigned = rows
            else:
                _, conf = assign(f'S2-{seed}')
                assigned = [(i,r,x,y,float(conf[i])) for i,r,x,y,_ in rows]
            graph = build(assigned,hidden if rank else set(),name)
            trials = [retrieve(graph,cap,r.copy()) for r in queries]
            if name == 'cap128':
                meta['pilot'] = sorted(pilot_ids(trials))
            if rank and seed is None and any(r['ids']!=g['edges'] for r,g in zip(trials,gold)):
                raise ValueError('ranking mismatch')
            dump(folder/(name+'.gz'),trials)
    graph = build(facts,set(),'edits')
    rng = Random(1977)
    edits = []
    for cap in (8,16,32,64):
        pool = []
        for x,y in sorted(goals):
            edges = cn.retrieve(graph,x,cap)
            nodes = {x}|{e[3] for e in edges}
            extra = next((e for e in graph.get(('IsA',y),{}).values() if e[3] not in nodes),None)
            if y in nodes and extra:
                pool.append((x,y,edges,extra))
        for x,y,edges,extra in rng.sample(pool,30):
            change = next(e[0] for e in edges if e[3]==y)
            rest = [e[0] for e in edges if e[0]!=change]
            for op in ['initial','insert','revise','retract','grow','shrink']:
                ids = rest + ([change] if op in ('insert','revise') else
                              [extra[0]] if op=='grow' else [])
                edits.append(dict(base('edits',x,y,f'/{cap}/{op}'),op=op,ids=ids,cap=cap,
                                  change=change,extra=extra[0],selected=True,class_selected=True))
    dump(folder/'edits.gz',edits)
    cases = []
    for p in paths.design(facts):
        links = p.pop('links')
        x,y = p.pop('x'),p.pop('y')
        ids = [int(i) for i,*_ in links]
        class_path = admit(x,y,[e for e in links if (e[0]-1)%101295+1 not in props])
        cases.append(dict(base('paths',x,y,f"/{p['depth']}/{p['paths']}/{p['kind']}"),
                          **p,ids=ids,zeros=[i for i,_,_,s,_ in links if not s],
                          selected=True,class_selected=class_path))
    dump(folder/'paths.gz',cases)
    if len(cases)!=2016 or len(edits)!=720:
        raise ValueError('incomplete design')
    (folder/'design.json').write_text(json.dumps(meta,sort_keys=True))
    return meta


def inputs(row, records, mapping, clean):
    s,c = mapping
    links = []
    for i in row['ids']:
        source = (i-1)%101295+1
        f = records[source]
        audit_predicate(f['rel'])
        if clean and f['kind'] == 'HasProperty':
            continue
        strength = 0. if i in row.get('zeros',()) else float(s[source])
        conf = f['c'] if c is None else float(c[source])
        if row.get('op') == 'revise' and i==row['change']:
            strength, i = .5*strength, 202590+i
        links.append([i,f['x'],f['y'],strength,conf])
    return links


def selected(x,y,export):
    return admit(x,y,[(i,a,b) for i,rel,a,b,_ in export if rel=='IsA'])
