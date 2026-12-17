"""Controlled changes to the frozen benchmark models."""
from math import prod

from reference import assignments, graph, lookup, parse, solve
from validation import CASES, compare, validate


def marginal(factors, target):
    fs = graph(factors)
    domains = {x: n for scope, _ in fs.values() for x, n in scope.items()}
    weights = [0, 0]
    for a in assignments(domains):
        weights[a[target]] += prod(lookup(t, s, a) for s, t in fs.values())
    return weights[1]/sum(weights)


def render(node):
    if isinstance(node, list):
        return '(' + ' '.join(map(render, node)) + ')'
    if isinstance(node, float) and node.is_integer():
        return str(int(node))
    return str(node)


def feedback(execute=None):
    ring = CASES['ring_11']
    if execute:
        answer = execute('ring', f"!(println! {ring['query']})", False)
        if ring['native'] not in answer.splitlines():
            raise AssertionError(answer)
    print('C->A strength, exact C, BP C, sweeps')
    for strength in (None, .02, .2, .4, .64, .8):
        factors = parse(ring['factors'])
        if strength is None:
            factors.pop()
            compare(factors, parse(CASES['chain_11']['factors']), 'remove feedback')
        else:
            factors[-1][2][1] = [1-strength, strength]
        exact = marginal(factors, 'C')
        result = (validate(execute, f'feedback {strength}', render(factors))
                  if execute else solve(factors, 150, 1e-9, .8)[1])
        estimate = {x: v for _, x, v in result[-1]}['C'][1]
        print(str(strength), f'{exact:.8f} {estimate:.8f}', result[2])
        if strength in (None, .02) and abs(exact-estimate) > 1e-8:
            raise AssertionError(result)
        if strength == .64:
            compare(exact, ring['exact'], 'ring enumeration')
            compare(round(estimate, 8), ring['bp'], 'ring fixed point')


if __name__ == '__main__':
    feedback()
