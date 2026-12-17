"""Target matching and retrieval on the pinned PLN agenda."""
from time import perf_counter
from reference import parse

PHASES = ('cold','warm','update')
MODES = ('forward','backward','hybrid')
DEADLINE_MS = 100
STEPS, TASKS, BELIEFS = 12, 10, 100


def targets(nodes, workload):
    return nodes[-1:] if workload == 'single' else nodes[:]


def select(edges, goals, mode):
    # Preserve original evidence IDs even when relevance filtering drops links.
    links = list(enumerate(edges,2))
    if mode == 'forward':
        return links
    needed = set(goals)
    reachable = {edges[0][0]}
    for _ in range(len(edges)):
        old = len(needed), len(reachable)
        for x,y,_ in edges:
            if y in needed:
                needed.add(x)
            if x in reachable:
                reachable.add(y)
        if old == (len(needed),len(reachable)):
            break
    return [(i,e) for i,e in links if e[1] in needed and
            (mode == 'backward' or e[0] in reachable)]


def timed(execute, expressions, extended):
    lines = [f'!(println! (let* (($t (current-time)) ($a {expr}) ($u (current-time))) '
             f'(Measured {i} (- $u $t) $a)))' for i,expr in enumerate(expressions)]
    out = execute('evaluation','\n'.join(lines),extended)
    rows = [parse(s) for s in out.splitlines() if s.startswith('(Measured ')]
    if [r[1] for r in rows] != list(range(len(lines))):
        raise ValueError(f'missing timed result: {out[-300:]}')
    return [(1000*t,a) for _,_,t,a in rows]


def native(execute, jobs, ms=DEADLINE_MS):
    queries, prep = [], []
    for prior,edges,goals,mode in jobs:
        start = perf_counter()
        selected = select(edges,goals,mode)
        kb = [f'(Sentence ({edges[0][0]} (stv {prior} 0.5)) (1))']
        kb.extend(f'(Sentence ((Implication {x} {y}) (stv {s} 0.75)) ({i}))'
                  for i,(x,y,s) in selected)
        prep.append((perf_counter()-start)*1000)
        queries.append('(let $kb ('+' '.join(kb)+') ('+' '.join(
            f'(PLN.Query $kb {goal} {STEPS} {TASKS} {BELIEFS})' for goal in goals)+'))')
    baseline = timed(execute,queries,False)
    replay = timed(execute,queries,True)
    rows = []
    for setup,(duration,answers),(_,again) in zip(prep,baseline,replay):
        elapsed = setup+duration
        timeout = elapsed > ms
        available = [None if timeout or not a else a[0][1] for a in answers]
        rows.append(dict(ms=elapsed, p=available, proofs=answers,
                         matches=sum(bool(a) and a == b for a,b in zip(answers,again)),
                         identical=answers == again,
                         status='Timeout' if timeout else 'OK' if None not in available else 'Abstain'))
    return rows
