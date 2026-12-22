"""Isolated pgmpy variable elimination on discrete Markov potentials."""
from itertools import combinations
import json
import sys

from pgmpy.factors.discrete import DiscreteFactor
from pgmpy.inference import VariableElimination
from pgmpy.models import DiscreteMarkovNetwork


def solve(data):
    graph = DiscreteMarkovNetwork()
    graph.add_nodes_from(data['names'])
    for scope, shape, values in data['tables']:
        graph.add_edges_from(combinations(scope, 2))
        graph.add_factors(DiscreteFactor(scope, shape, values))
    solver = VariableElimination(graph)
    rows = {}
    for x in data['names']:
        factor = solver.query([x], elimination_order='greedy', show_progress=False)
        if not factor.values.sum() > 0:
            raise ValueError('no positive marginal mass')
        rows[x] = factor.normalize(inplace=False).values.tolist()
    return rows


if __name__ == '__main__':
    print(json.dumps(solve(json.load(sys.stdin)), allow_nan=False))
