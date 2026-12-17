"""Matched binary problems. Only the exhaustive reference runs in Python."""
from itertools import product
from math import prod
from random import Random
import re
from statistics import mean, median

CASES = {
    'chain': ('AB BC', 'C'),
    'diamond': ('AB AC BD CD', 'D'),
    'ring': ('AB BC CA', 'C'),
    'two_loops': ('AB BC CA BD DA', 'D'),
}
REPEATS = 5


def problem(arcs, target, seed):
    rng = Random(seed)
    prior = rng.randint(30, 70) / 100
    edges = [(a, b, rng.randint(35, 85) / 100) for a, b in arcs.split()]
    names = sorted(set(arcs.replace(' ', '')))
    total = hit = 0
    for bits in product((0, 1), repeat=len(names)):
        state = dict(zip(names, bits))
        weight = prior if state['A'] else 1 - prior
        ps = [(state[b], s if state[a] else 0.02) for a, b, s in edges]
        weight *= prod(p if y else 1 - p for y, p in ps)
        total += weight
        hit += weight * state[target]

    kb = [f'(Sentence (A (stv {prior} 0.5)) (1))']
    fs = [f'(Factor ((A 2)) ({1-prior} {prior}))']
    for i, (a, b, s) in enumerate(edges, 2):
        kb.append(f'(Sentence ((Implication {a} {b}) (stv {s} 0.75)) ({i}))')
        fs.append(f'(Factor (({a} 2) ({b} 2)) ((0.98 0.02) ({1-s} {s})))')
    return (hit / total, f'(PLN.Query ({" ".join(kb)}) {target} 12)',
            f'(BP.run ({" ".join(fs)}) 150 0.000000001 0.8)')


def measure(execute, name, expr, extended, repeats):
    # One warmup. Time inside PeTTa, excluding loading and final printing.
    line = (f'!(println! (let* (($start (current-time)) ($v {expr}) '
            '($end (current-time))) (Sample (- $end $start) $v)))\n')
    out = execute(name, line * (1 + repeats), extended)
    rows = re.findall(r'^\(Sample (\S+) (.*)\)$', out, re.M)
    if len(rows) != repeats + 1 or len(set(v for _, v in rows)) != 1:
        raise RuntimeError(f'{name}: missing or unstable results: {out[-500:]}')
    return rows[0][1], 1000 * median(float(t) for t, _ in rows[1:])


def run(execute):
    print('case seed exact PLN-strength BP-prob PLN-ms BP-ms steps status residual')
    for case, (arcs, target) in CASES.items():
        results = []
        for seed in (11, 23, 47):
            exact, query, solve = problem(arcs, target, seed)
            native, pt = measure(execute, 'plain', query, False, REPEATS)
            replay, _ = measure(execute, 'replay', query, True, 1)
            if native != replay:
                raise AssertionError((native, replay))
            result, bt = measure(execute, 'solve', solve, True, REPEATS)
            status, steps, residual = result.split()[1:4]
            bp = float(re.search(rf'\(Belief {target} \(\S+ ([^)]+)', result)[1])
            match = re.search(r'\(stv (\S+)', native)
            pln = float(match[1]) if match else None
            if case == 'chain' and (abs(bp-exact) > 1e-8 or pln is None or abs(pln-exact) > 1e-12):
                raise AssertionError((native, result, exact))
            print(case, seed, f'{exact:.8f}', '-' if pln is None else f'{pln:.8f}',
                  f'{bp:.8f} {pt:.4f} {bt:.4f}', steps, status, residual, flush=True)
            results.append((None if pln is None else abs(pln-exact), abs(bp-exact),
                            pt, bt, status == 'Converged'))
        pe, be, pt, bt, converged = zip(*results)
        available = [e for e in pe if e is not None]
        print(f'{case} PLN answered {len(available)}/3, BP converged {sum(converged)}/3, '
              f'MAE PLN {mean(available) if available else float("nan"):.8f} BP {mean(be):.8f}, '
              f'median ms PLN {median(pt):.4f} BP {median(bt):.4f}')
    print('PASS identical native query results with and without extensions')
