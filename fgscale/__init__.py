"""Janus entry points for optional numerical kernels."""
from .indexed import Graph, Unsupported


def solve(factors, limit, tolerance, rate):
    try:
        return Graph(factors).solve(limit, tolerance, rate)
    except Unsupported:
        return ['Unsupported']
