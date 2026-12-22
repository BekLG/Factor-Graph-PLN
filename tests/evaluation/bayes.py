"""Prepare pinned Bayesian networks without running held-out inference."""
from itertools import product
from math import prod

from .imported import models


def networks(cache, split):
    yield from models(cache, split, task='BIF')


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
