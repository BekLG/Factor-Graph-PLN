"""Freeze PCG64 draws once, then replay solver-independent BIF requests."""
from dataclasses import dataclass, replace
from graphlib import TopologicalSorter
from hashlib import sha256
import json
from math import fsum

from .bayes import joint, networks
from .bif_cases import asia_cases
from .splits import write


@dataclass(frozen=True)
class Request:
    phase: str
    evidence: tuple
    targets: tuple

    @property
    def problem(self):
        return self.evidence, self.targets

    def fresh(self):
        return replace(self, phase='fresh')


def seed(source, replicate, purpose):
    key = f'1977|BIF|{source}|{replicate}|{purpose}'
    return int.from_bytes(sha256(key.encode()).digest()[:8], 'big')


def sample(model, factors, order, rng):
    states = {}
    for child in order:
        f = factors[child]
        offset = 0
        for parent in f.scope[:-1]:
            offset = offset * len(model.domains[parent]) + states[parent]
        n = len(model.domains[child])
        row = f.values[offset*n:(offset+1)*n]
        # Scale the draw to the actual rounded CPT mass. Never edit the CPT.
        draw = rng.random() * fsum(row)
        positive = [i for i, p in enumerate(row) if p > 0]
        states[child] = next((i for i in positive if draw < fsum(row[:i+1])),
                             positive[-1])
    return [states[x] for x in model.domains]


def generate(row, model):
    from numpy.random import Generator, PCG64
    factors = {f.child:f for f in model.factors}
    graph = TopologicalSorter()
    for x in model.domains:
        graph.add(x)
    for x in model.domains:
        graph.add(x, *factors[x].scope[:-1])
    order = tuple(graph.static_order())
    n = len(order)
    for replicate in range(30):
        world = seed(model.source, replicate, 'assignment')
        reveal = seed(model.source, replicate, 'permutation')
        yield dict(id=model.source, model=row['model'], split=row['split'],
                   replicate=replicate, assignment_seed=world, permutation_seed=reveal,
                   states=sample(model, factors, order, Generator(PCG64(world))),
                   order=Generator(PCG64(reveal)).permutation(n).tolist(),
                   counts=sorted({0, n//10, 3*n//10}))


def requests(model, record, count, mode):
    """One process sequence. Use step.fresh() for the paired cold control."""
    if record['id'] != model.source or count not in record['counts'] or mode not in ('single','all'):
        raise ValueError('invalid BIF request')
    names = tuple(model.domains)
    order = record['order']
    if sorted(order) != list(range(len(names))) or count+1 >= len(names):
        raise ValueError('invalid permutation or no spare update variable')
    single = names[order[-1]]

    def step(phase, k):
        evidence = tuple((names[i], record['states'][i]) for i in order[:k])
        observed = dict(evidence)
        targets = (single,) if mode == 'single' else tuple(x for x in names if x not in observed)
        return Request(phase, evidence, targets)

    base = step('fresh', count)
    return (base, replace(base, phase='warm'), step('add', count+1),
            replace(base, phase='retract'))


def prepare(cache, output, split):
    import numpy as np
    rows = []
    summary = dict(numpy=np.__version__, generator='PCG64', master_seed=1977, networks={})
    for row, model in networks(cache, split):
        rows.extend(generate(row, model))
        info = dict(split=row['split'], variables=len(model.variables))
        if model.source == 'asia.bif.gz':
            info['mass'], info['marginals'] = joint(model)
            info["cases"] = asia_cases(model)
        summary['networks'][model.source] = info
    stem = 'bif' if split is None else 'bif-' + split
    write(output, stem + '.json', summary)
    (output / (stem + '.jsonl')).write_text(''.join(
        json.dumps(r, separators=(',',':'), sort_keys=True)+'\n' for r in rows))
    print(f'{len(rows)} replicates, {sum(len(r["counts"])*2 for r in rows)} BIF sequences')
