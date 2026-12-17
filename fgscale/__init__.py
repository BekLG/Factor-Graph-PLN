"""Janus entry points for optional numerical kernels."""
from .indexed import Graph, Unsupported


def solve(factors, limit, tolerance, rate):
    try:
        return Graph(factors).solve(limit, tolerance, rate)
    except Unsupported:
        return ['Unsupported']


def batch(graphs, limit, tolerance, rate):
    from .sparse import LogGraph
    results = []
    for factors in graphs:
        try:
            results.append(LogGraph(factors).solve(limit, tolerance, rate))
        except Unsupported:
            results.append(['Unsupported'])
    return results


def asynchronous(factors, budget, tolerance, rate, fair_every):
    from .residual import Residual
    try:
        return Residual(factors).run(budget,tolerance,rate,fair_every)
    except Unsupported:
        return ['Unsupported']
