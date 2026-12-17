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


def potentials(query):
    """Read only strengths from the native KB. Confidence remains proof metadata."""
    _, kb, _, _ = query
    result = []
    for _, (term, (_, strength, confidence)), ids in kb:
        row = [1-strength, strength]
        if isinstance(term, str):
            result.append(['Factor', [[term, 2]], row])
        else:
            _, x, y = term
            result.append(['Factor', [[x, 2], [y, 2]], [[.98, .02], row]])
    return result


def mapping(execute=None):
    print('diamond, edge product, conditional table, conditional BP')
    for name, case in CASES.items():
        query = parse(case['query'])
        factors = parse(case['factors'])
        compare(potentials(query), factors, name)
        for sentence in query[1]:
            sentence[1][1][2] = .123
        compare(potentials(query), factors, 'confidence independence')
        compare(marginal(factors, case['target']), case['exact'], name)
        if not name.startswith('diamond'):
            continue
        # Normalize D separately for each B,C pair. This preserves the upstream law.
        rows = []
        for b in factors[-2][2]:
            rows.append([])
            for c in factors[-1][2]:
                weights = [u*v for u, v in zip(b, c)]
                rows[-1].append([w/sum(weights) for w in weights])
        model = factors[:-2] + [['Factor', [['B', 2], ['C', 2], ['D', 2]], rows]]
        compare(marginal(model, 'A'), factors[0][2][1], 'upstream prior')
        exact = marginal(model, 'D')
        result = (validate(execute, name, render(model))
                  if execute else solve(model, 150, 1e-9, .8)[1])
        bp = {x: v for _, x, v in result[-1]}['D'][1]
        print(name, f"{case['exact']:.8f} {exact:.8f} {bp:.8f}")


if __name__ == '__main__':
    feedback()
    mapping()
