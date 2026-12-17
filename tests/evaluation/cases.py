"""Fixed, paired parameter draws. No benchmark results enter generation."""
from math import prod
from random import Random

CAP = 256  # total input potential entries


def seeds():
    return Random(1977).sample(range(1,2**31),30)


def design(name,n,extra=(),cycle=0,strong=False,arity=2,states=2,hard=False):
    arcs = [(i,i+1) for i in range(n-1)] + list(extra)
    return dict(name=name,n=n,arcs=arcs,density=len(arcs)/(n*(n-1)),
                cycle=cycle,strong=strong,arity=arity,states=states,hard=hard)


def designs():
    yield design('chain3',3)
    yield design('ring3',3,[(2,0)],3)
    yield design('ring3_strong',3,[(2,0)],3,True)
    yield design('chords4',4,[(0,2),(1,3)],3)
    yield design('dense4',4,[(0,2),(1,3),(0,3),(3,0)],3)
    yield design('triple4',4,arity=3)
    yield design('three_state4',4,states=3)
    yield design('observed4',4,hard=True)
    yield design('ring6',6,[(5,0)],6)
    # Retrieval stress case: X2-X3 distracts, and X4 has no native source.
    fork = design('fork6',6)
    fork['arcs'] = [(0,1),(1,5),(0,2),(2,3),(4,5)]
    yield fork
    for n in (6,12,24,48,96):
        yield design(f'chain{n}',n)


def cells(fs):
    return sum(prod(n for _,n in axes) for _,axes,_ in fs)


def make(c, seed, update=False):
    rng = Random(seed)
    nodes = [f'X{i}' for i in range(c['n'])]
    prior = rng.randint(30,70)/100
    if update:
        prior = round(prior+.15,2)
    n = c['states']
    fs, edges = [], []

    def factor(axes, table):
        fs.append(['Factor',[[nodes[i],n] for i in axes],table])

    def row(p):
        return [(1-p)/(n-1) if i != 1 else p for i in range(n)]

    factor([0],row(prior))
    for i,j in c['arcs']:
        u = rng.random()
        s = round(.90+.08*u if c['strong'] else .35+.5*u,6)
        edges.append((nodes[i],nodes[j],s))
        factor([i,j],[row(s if state == 1 else .02) for state in range(n)])
    if c['arity'] == 3:
        factor([0,1,2],[[[1,2],[3,1]],[[2,1],[1,3]]])
    if c['hard']:
        factor([2],[0,1])
    return dict(nodes=nodes,prior=prior,edges=edges,fs=fs,
                native=n == 2 and c['arity'] == 2 and not c['hard'] and len(nodes) <= 6)
