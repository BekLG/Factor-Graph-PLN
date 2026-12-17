"""Small-graph validation only. Enumerate table coordinates instead of contracting axes."""
from itertools import product
from math import fsum, prod
import re


def parse(text):
    stack = [[]]
    for token in re.findall(r'\(|\)|[^\s()]+', text):
        if token == '(':
            stack.append([])
        elif token == ')':
            node = stack.pop()
            stack[-1].append(node)
        else:
            try:
                token = float(token)
            except ValueError:
                pass
            stack[-1].append(token)
    (root,) = stack
    (value,) = root
    return value


def assignments(domains):
    for values in product(*(range(n) for n in domains.values())):
        yield dict(zip(domains, values))


def lookup(table, scope, assignment):
    for x in scope:
        table = table[assignment[x]]
    return table


def graph(factors):
    # PeTTa numbers occurrences from the end, including duplicate tables.
    return {len(factors)-i: ({x: int(n) for x, n in axes}, table)
            for i, (_, axes, table) in enumerate(factors)}


def norm(weights):
    z = fsum(weights)
    if not z:
        raise ValueError('zero local support')
    return z, [w/z for w in weights]


def solve(factors, limit, tolerance, rate):
    fs = graph(factors)
    domains = {x: n for scope, _ in fs.values() for x, n in scope.items()}
    messages = {(i, x): [1/n]*n for i, (scope, _) in fs.items() for x, n in scope.items()}
    history = {}

    def incoming(x, skip=None):
        others = [m for (j, y), m in messages.items() if y == x and j != skip]
        return norm([prod(m[s] for m in others) for s in range(domains[x])])

    for k in range(1, limit+1):
        cavities = {edge: incoming(x, i) for edge in messages for i, x in [edge]}
        updated = {}
        residual = 0
        for (i, x), old in messages.items():
            scope, table = fs[i]
            weights = [0.0]*domains[x]
            for a in assignments(scope):
                weights[a[x]] += lookup(table, scope, a) * prod(
                    cavities[i, y][1][a[y]] for y in scope if y != x)
            z, raw = norm(weights)
            delta = fsum(abs(p-q) for p, q in zip(old, raw))
            residual = max(residual, delta)
            new = [(1-rate)*p + rate*q for p, q in zip(old, raw)]
            updated[i, x] = new
            history[k, i, x] = [*cavities[i, x], z, raw, delta, new]
        messages = updated
        beliefs = {x: incoming(x)[1] for x in domains}
        history[k, 'summary'] = [residual, [['Belief', x, v] for x, v in beliefs.items()]]
        if residual <= tolerance:
            break
    return history, ['Result', 'Converged' if residual <= tolerance else 'Limit',
                     k, residual, history[k, 'summary'][1]]
