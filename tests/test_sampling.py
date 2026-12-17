"""Matched budget in joint density evaluations, including Gibbs warmup."""
from math import sqrt
from statistics import mean, variance

from audit import enumerate_joint, render
from reference import parse
from test_elimination import evaluate
from validation import CASES, compare

SEEDS = (17, 173, 1733, 17333)
WARMUP, DRAWS = 32, 192
# One sweep evaluates all four AB assignments and both C assignments.
COST = (WARMUP + DRAWS) * 6
MAX_ERROR = 0.08


def diagnostics(importance, chains):
    weights = [w for draws in importance for _, w, x in draws]
    estimate = sum(w*x for draws in importance for _, w, x in draws)/sum(weights)
    ess = sum(weights)**2 / sum(w*w for w in weights)
    ise = sqrt(sum((w*(x-estimate))**2 for draws in importance for _, w, x in draws))/sum(weights)
    series = [[x for _, w, x in draws[WARMUP:]] for draws in chains]
    means = list(map(mean, series))
    within = mean(map(variance, series))
    rhat = sqrt((DRAWS-1)/DRAWS + variance(means)/within)
    batches = [mean(xs[i:i+16]) for xs in series for i in range(0, DRAWS, 16)]
    se = sqrt(variance(batches)/len(batches))
    return estimate, ess, ise, mean(means), within/se**2, se, rhat


def run(execute):
    for name in ('ring_11', 'ring_47'):
        case = CASES[name]
        fs = case['factors']
        factors = parse(fs)
        exact = enumerate_joint(factors)[1]['C'][1]
        groups = render([factors[:1], factors[1:]])
        region, refused = evaluate(execute, f'(Region.run {groups} 64 30)',
                                    f'(Region.run {groups} 63 30)')
        compare(region[1], 'Converged', 'grouped cycle')
        compare({x:p for _,x,p in region[-1]}['C'][1], exact, 'region marginal')
        compare(refused[0], 'OverBudget', 'region preflight')
        importance, chains = [], []
        for i, seed in enumerate(SEEDS):
            start = i % 2
            a, b = evaluate(execute, f'(IS.run {fs} C {seed} {COST})',
                f'(Gibbs.run {fs} C ((A B) (C)) ((A {start}) (B {start}) (C {start})) '
                f'{seed} {WARMUP+DRAWS})')
            compare([len(a),len(b)], [COST,WARMUP+DRAWS], 'sample counts')
            importance.append(a)
            chains.append(b)
        p, n, se, q, m, err, r = diagnostics(importance, chains)
        print(f'{name} exact {exact:.6f}, IS {p:.6f} ESS {n:.1f} SE {se:.5f}, '
              f'Gibbs {q:.6f} ESS {m:.1f} SE {err:.5f} Rhat {r:.3f}', flush=True)
        if max(abs(p-exact),abs(q-exact)) > MAX_ERROR or r > 1.15 or min(n,m) < 40:
            raise AssertionError(f'{name} sampling regression')
    print(f'PASS cycle regions and samplers at {COST} joint evaluations per seed')
