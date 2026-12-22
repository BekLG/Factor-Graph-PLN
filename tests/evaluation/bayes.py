"""Prepare pinned Bayesian networks without running held-out inference."""
from itertools import product
from math import prod

from .imported import models


# Expected (variable, directed edge) counts from the experimental protocol.
ROSTER = {
    'development': {'asia': (8, 8), 'alarm': (37, 46)},
    'held-out': {'insurance': (27, 52), 'hailfinder': (56, 66),
                 'andes': (223, 338), 'pigs': (441, 592),
                 'link': (724, 1125), 'munin': (1041, 1397)},
}


def validate_network(row, model):
    name = row['file'].removesuffix('.bif.gz')
    dimensions = len(model.variables), sum(len(f.scope)-1 for f in model.factors)
    if (model.source != row['file'] or
            ROSTER[row['split']].get(name) != dimensions):
        raise ValueError(f'unexpected BIF identity, split or dimensions: {model.source}')


def networks(cache, split):
    remaining = {name + '.bif.gz' for group, names in ROSTER.items()
                 if split in (None, group) for name in names}
    for row, model in models(cache, split, task='BIF'):
        validate_network(row, model)
        if model.source not in remaining:
            raise ValueError(f'duplicate network: {model.source}')
        remaining.remove(model.source)
        yield row, model
    if remaining:
        raise ValueError(f'missing networks: {sorted(remaining)}')


def joint(model):
    """Enumerate projected tables on tiny development fixtures only."""
    if prod(map(len, model.domains.values())) > 65536:
        raise ValueError('joint enumeration exceeds development budget')
    tables = model.project('dense')
    totals = {x: [0.] * len(states) for x, states in model.domains.items()}
    mass = 0.
    for values in product(*(range(len(row)) for row in totals.values())):
        assignment = dict(zip(model.symbols.values(), values))
        weight = 1.
        for _, axes, table in tables:
            for symbol, _ in axes:
                table = table[assignment[symbol]]
            weight *= table
        mass += weight
        for name, state in zip(totals, values):
            totals[name][state] += weight
    if not mass:
        return 0., {}
    return mass, {x: [v/mass for v in row] for x, row in totals.items()}
