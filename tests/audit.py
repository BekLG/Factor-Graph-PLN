"""Controlled changes to the frozen benchmark models."""
from fractions import Fraction
from math import prod

from reference import assignments, graph, lookup, parse, solve
from validation import CASES, compare, validate


def enumerate_joint(factors):
    """Exact rational arithmetic over the decimal representation of each weight."""
    fs = graph(factors)
    domains = {x: n for scope, _ in fs.values() for x, n in scope.items()}
    counts = {x: [Fraction(0)]*n for x, n in domains.items()}
    z = Fraction(0)
    for a in assignments(domains):
        w = prod(Fraction(str(lookup(t, s, a))) for s, t in fs.values())
        z += w
        for x, state in a.items():
            counts[x][state] += w
    if not z:
        return z, None
    return z, {x: [float(w/z) for w in row] for x, row in counts.items()}


def marginal(factors, target):
    return enumerate_joint(factors)[1][target][1]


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


def stress(execute):
    tiny = '0.' + '0'*99
    forest = ('((Factor ((A 2) (B 3) (C 2)) (((1 0) (0 2) (1 1)) ((0 3) (0 0) (4 0)))) '
              '(Factor ((A 2)) (0 1)) (Factor ((C 2) (D 2)) ((0 1) (1 0))) '
              f'(Factor ((E 2)) ({tiny}1 {tiny}3)))')
    _, exact = enumerate_joint(parse(forest))
    result = validate(execute, 'forest', forest, rate=1)
    for _, x, row in result[-1]:
        compare(row, exact[x], x)
    compare(len(result[-1]), len(exact), 'forest coverage')

    edge = '(Factor ((A 2) (B 2)) ((3 1) (1 1)))'
    parallel = f'({edge} {edge})'
    z, exact = enumerate_joint(parse(parallel))
    compare([float(z), exact['A'][1]], [12, 1/6], 'duplicate occurrences')
    validate(execute, 'parallel', parallel)

    conflict = '((Factor ((A 2)) (1 0)) (Factor ((A 2)) (0 1)))'
    compare(enumerate_joint(parse(conflict))[1], None, 'conflict')
    out = execute('conflict', f'!(println! (collapse (BP.run {conflict} 5 0 1)))', True)
    if '()' not in out.splitlines():
        raise AssertionError(out)

    # No two-colouring exists. Every local update still accepts uniform inputs.
    edges = ' '.join(f'(Factor (({a} 2) ({b} 2)) ((0 1) (1 0)))'
                     for a, b in ('AB', 'BC', 'CA'))
    odd = f'({edges})'
    compare(enumerate_joint(parse(odd))[1], None, 'odd cycle global support')
    compare(validate(execute, 'odd', odd)[1:4], ['Converged', 1, 0], 'local fixed point')

    # A bias breaks symmetry. Undamped updates circulate around the odd cycle.
    biased = f'({edges} (Factor ((A 2)) (1 3)))'
    history, _ = solve(parse(biased), 14, 0, 1)
    compare(history[8, 'summary'], history[14, 'summary'], 'period six')
    if history[8, 'summary'] == history[11, 'summary']:
        raise AssertionError('expected oscillation')
    compare(validate(execute, 'oscillation', biased, 14, 0, 1)[1:3], ['Limit', 14], 'cap')
    print('PASS finite-domain enumeration, tiny weights, parallel edges, zero support and oscillation')


if __name__ == '__main__':
    feedback()
    mapping()
