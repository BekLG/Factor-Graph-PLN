"""STV layer: confidence-aware rows, revision merge and delta-method confidence."""
from fractions import Fraction as F
from itertools import product
from math import exp, isclose, log, sqrt
import re

from benchmark import CASES, problem
from test_elimination import evaluate


def close(actual, expected, path, tol=1e-12):
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            raise AssertionError(f'{path}: {actual} vs {expected}')
        for i, (a, e) in enumerate(zip(actual, expected)):
            close(a, e, f'{path}[{i}]', tol)
    elif isinstance(expected, (int, float, F)):
        if not isclose(actual, float(expected), rel_tol=tol, abs_tol=tol):
            raise AssertionError(f'{path}: {actual} vs {float(expected)}')
    elif actual != expected:
        raise AssertionError(f'{path}: {actual} vs {expected}')


def jeffreys(s, c):
    if c == 1:
        return F(s)  # The limit of (s*n + 0.5)/(n + 1) as n grows.
    n = F(c)/(1-F(c))
    return (F(s)*n + F(1, 2))/(n + 1)


def joint(params, target):
    """Weights N (target true) and Z of the product model, as fractions."""
    names = sorted({x for term, _ in params for x in ((term,) if isinstance(term, str) else term[1:])})
    n = z = F(0)
    for bits in product((0, 1), repeat=len(names)):
        state = dict(zip(names, bits))
        w = F(1)
        for term, t in params:
            if isinstance(term, str):
                w *= t if state[term] else 1-t
            else:
                p = t if state[term[1]] else F(2, 100)
                w *= p if state[term[2]] else 1-p
        z += w
        n += w*state[target]
    return n, z


def delta(sentences, target, mode):
    """Exact marginal and delta-method c. N and Z are affine in each weight."""
    params = [(term, F(s) if mode == 'Plugin' else jeffreys(s, c)) for term, s, c in sentences]
    n, z = joint(params, target)
    var = F(0)
    for i, (term, s, c) in enumerate(sentences):
        n0, z0 = joint(params[:i] + [(term, F(0))] + params[i+1:], target)
        n1, z1 = joint(params[:i] + [(term, F(1))] + params[i+1:], target)
        slope = ((n1-n0)*z - n*(z1-z0))/z**2
        w = F(c)/(1-F(c))
        a, b = F(s)*w + F(1, 2), (1-F(s))*w + F(1, 2)
        var += slope**2 * a*b/((a+b)**2*(a+b+1))
    p = n/z
    eff = max(F(0), p*(1-p)/var - 1)
    return float(p), float(eff/(eff+1))


# Hand cases: ordinary, c = 0, z = 0, then the edge cases c = 1 and p = 0 or 1.
INTERVALS = [(.2, .75, 1.96), (.5, 0, 1.96), (.3, .6, 0), (.3, 1, 1.96), (0, 1, 1.96),
             (0, .5, 1.96), (1, .2, 1.96)]


def interval(p, c, z):
    """inverse-logit(logit(p) -/+ z*sd), sd = 1/sqrt(p(1-p)(n_eff+1)), n_eff = c/(1-c)."""
    if c >= 1:
        return [p, p]
    if p <= 0 or p >= 1:
        return [0, 1]
    sd = 1/sqrt(p*(1-p)*(c/(1-c) + 1))
    expit = lambda x: 1/(1 + exp(-x))
    return [expit(log(p/(1-p)) - z*sd), expit(log(p/(1-p)) + z*sd)]


def kb(sentences, stamps=None):
    rows = []
    for i, (term, s, c) in enumerate(sentences, 1):
        head = term if isinstance(term, str) else f'(Implication {term[1]} {term[2]})'
        ids = stamps[i-1] if stamps else str(i)
        rows.append(f'(Sentence ({head} (stv {s} {c})) ({ids}))')
    return '(' + ' '.join(rows) + ')'


def run(execute):
    # Plugin reproduces the benchmark factors bit for bit.
    queries, expected = [], []
    for case, (arcs, target) in CASES.items():
        for seed in (11, 23, 47):
            _, query, solve = problem(arcs, target, seed)
            queries.append(re.fullmatch(r'\(PLN\.Query (\(.*\)) \w+ 12\)', query)[1])
            expected.append(re.fullmatch(r'\(BP\.run (\(.*\)) 150 \S+ 0\.8\)', solve)[1])
    chain = [('A', .6, .5), (('Implication', 'A', 'B'), .8, .75), (('Implication', 'B', 'C'), .7, .75)]
    edges = chain + [(('Implication', 'C', 'D'), .9, 0), (('Implication', 'A', 'D'), .3, 1)]
    pair = ('Implication', 'A', 'B')
    dup = [('A', .6, .5), (pair, .8, .5), (pair, .4, .5)]
    bound = [('A', .6, .5), (pair, 0, .5), (('Implication', 'B', 'C'), 1, .75)]
    ring = [('A', .45, .5), (pair, .7, .8), (('Implication', 'B', 'C'), .55, .9),
            (('Implication', 'C', 'A'), .64, .6)]
    tests = [f'(STV.compile {q} Plugin)' for q in queries] + [
        f'(STV.compile {kb(edges)} Jeffreys)',
        f'(STV.compile {kb(dup)} Plugin)',
        f'(STV.merge {kb(dup)})',
        f'(STV.merge {kb(dup + [(pair, .1, .9)], ["1", "2", "3", "2 4"])})',
        f'(STV.merge {kb(dup[:2] + [(pair, .3, .5)], ["1", "2", "2"])})',
        f'(STV.beliefs {kb(chain)} (C B) Jeffreys)',
        f'(STV.beliefs {kb(chain)} (C) Plugin)',
        f'(STV.beliefs {kb(bound)} (C) Plugin)',
        f'(STV.beliefs {kb(ring)} (C) Jeffreys)',
        *[f'(STV.interval (Belief X (stv {p} {c})) {z})' for p, c, z in INTERVALS],
        f'(let $b (STV.beliefs {kb(ring)} (C) Jeffreys) (STV.interval (car-atom $b) 1.96))']
    rows = evaluate(execute, *tests)
    plugin, rows = rows[:len(queries)], rows[len(queries):]
    from reference import parse
    for i, (got, want) in enumerate(zip(plugin, expected)):
        if got != parse(want):
            raise AssertionError(f'plugin {i}: {got} vs {want}')
    weights = [jeffreys(s, c) for _, s, c in edges]
    hand = [['Factor', [['A', 2]], [1-weights[0], weights[0]]]] + [
        ['Factor', [[x, 2], [y, 2]], [[.98, .02], [1-t, t]]]
        for ((_, x, y), _, _), t in zip(edges[1:], weights[1:])]
    close(rows[0], hand, 'jeffreys rows')
    close(weights[3:], [F(1, 2), F(3, 10)], 'jeffreys at c=0 and c=1')
    # Revision of disjoint stamps: one arc factor with the revised strength.
    w1, w2 = .5/(1-.5), .5/(1-.5)
    s = (w1*.8 + w2*.4)/(w1+w2)
    close(rows[1], [['Factor', [['A', 2]], [.4, .6]],
                    ['Factor', [['A', 2], ['B', 2]], [[.98, .02], [1-s, s]]]], 'merged factor')
    revised = ['Sentence', [['Implication', 'A', 'B'], ['stv', s, (w1+w2)/(w1+w2+1)]], [2, 3]]
    close(rows[2], [['Sentence', ['A', ['stv', .6, .5]], [1]], revised], 'revision')
    # Overlapping stamps: the higher confidence wins, the earlier on a tie.
    close(rows[3], [['Sentence', ['A', ['stv', .6, .5]], [1]],
                    ['Sentence', [['Implication', 'A', 'B'], ['stv', .1, .9]], [2, 4]]], 'overlap')
    close(rows[4], [['Sentence', ['A', ['stv', .6, .5]], [1]],
                    ['Sentence', [['Implication', 'A', 'B'], ['stv', .8, .5]], [2]]], 'tie')
    # Exact marginals and delta-method confidence against exact fractions.
    for row, sentences, targets, mode in [(rows[5], chain, 'CB', 'Jeffreys'), (rows[6], chain, 'C', 'Plugin'),
                                          (rows[7], bound, 'C', 'Plugin'), (rows[8], ring, 'C', 'Jeffreys')]:
        for (_, x, (_, p, c)), target in zip(row, targets):
            want_p, want_c = delta(sentences, target, mode)
            close([x, p], [target, want_p], f'{mode} {target} p')
            close(c, want_c, f'{mode} {target} c', 1e-6)
    # Logit-scale interval: hand cases, edge cases and one STV.beliefs output.
    close(interval(.2, .75, 1.96), [1/(1+exp(3.8362943611198906)), 1/(1+exp(-1.0637056388801094))], 'hand')
    for row, (p, c, z) in zip(rows[9:], INTERVALS):
        close(row, ['Interval', 'X', *interval(p, c, z)], f'interval {p} {c} {z}')
    want_p, want_c = delta(ring, 'C', 'Jeffreys')
    close(rows[-1], ['Interval', 'C', *interval(want_p, want_c, 1.96)], 'beliefs interval', 1e-6)
    _, x, (_, p, c) = rows[5][0]
    print(f'PASS {len(queries)} Plugin benchmark mappings, Jeffreys rows, revision merge and '
          f'delta-method confidence with {len(INTERVALS) + 1} logit intervals (chain C: stv {p:.6f} {c:.6f})')
