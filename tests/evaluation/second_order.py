"""Decimal-free Beta moments and a sampled posterior distribution check."""
from fractions import Fraction as F
from math import factorial, prod

from .dependence import counts
from .trials import stream

DRAWS = 16384


def likelihood(k,n):
    # Integrated likelihood of an ordered Bernoulli sequence under Beta(1/2,1/2).
    return F(factorial(2*k)*factorial(2*(n-k)),
             4**n*factorial(k)*factorial(n-k)*factorial(n))


def moment(k,n,r):
    return prod(F(2*k+1+2*j,2*(n+1+j)) for j in range(r))


def reference(stats, prior):
    a,b = stats
    pooled = tuple(map(sum,zip(a,b)))
    same = F(prior)*likelihood(*pooled)
    apart = (1-F(prior))*likelihood(*a)*likelihood(*b)
    w = same/(same+apart)

    def raw(i,j):
        return (w*moment(*pooled,i+j) +
                (1-w)*moment(*a,i)*moment(*b,j))

    mean = raw(1,1)
    collapsed = raw(1,0)*raw(0,1)
    return dict(mean=float(mean), variance=float(raw(2,2)-mean**2),
                sharing=float(w), collapsed=float(collapsed),
                covariance=float(mean-collapsed))


def simulate(case):
    """16 independent batches give standard errors for moments and quantiles."""
    import numpy as np
    stats = counts(case['batches'])
    w = reference(stats,case['shared_prior'])['sharing']
    rng = stream(case['id'],case['replicate'],'reference')
    def sample(k,n):
        return rng.beta(.5+k,.5+n-k,size=(16,DRAWS//16))
    common = sample(*map(sum,zip(*stats)))
    independent = sample(*stats[0])*sample(*stats[1])
    q = np.where(rng.random(common.shape)<w,common**2,independent)
    def se(values):
        return float(np.std(values,ddof=1)/4)
    tails = [.025,.975]
    return dict(draws=DRAWS,mean=float(q.mean()),variance=float(q.var(ddof=1)),
                mean_se=se(q.mean(axis=1)),variance_se=se(q.var(axis=1,ddof=1)),
                interval=np.quantile(q,tails).tolist(),
                interval_se=[se(x) for x in np.quantile(q,tails,axis=1)])


def prepare(output):
    import json
    from hashlib import sha256
    import numpy as np
    from .dependence import freeze
    from .splits import write

    freeze(output)
    path = output/'uncertainty-trials.jsonl'
    results = {}
    for line in path.read_text().splitlines():
        case = json.loads(line)
        exact = reference(counts(case['batches']),case['shared_prior'])
        sampled = simulate(case)
        for key in ('mean','variance'):
            if abs(exact[key]-sampled[key]) > 8*sampled[key+'_se']:
                raise ValueError(f"sampling disagreement for {case['id']} {key}")
        results[case['id']] = dict(exact=exact,mc=sampled)
    write(output,'uncertainty-reference.json',dict(rows=results, numpy=np.__version__,
          sha256=sha256(path.read_bytes()).hexdigest(), generator='PCG64', master_seed=1977))
