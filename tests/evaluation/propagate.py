"""Matched PeTTa point estimates and posterior quadrature for two successes."""
from itertools import product
from math import exp, lgamma, log

from .dependence import counts
from .trials import stream
from .workloads import timed

INTERVAL_DRAWS = 32768


def components(case):
    """Fit from the two evidence batches only. The latent binding is unobserved."""
    a,b = counts(case['batches'])
    pooled = tuple(map(sum,zip(a,b)))
    prior = case['shared_prior']

    def evidence(k,n):
        return lgamma(k+.5)+lgamma(n-k+.5)-lgamma(n+1)-2*lgamma(.5)

    if prior in (0.,1.):
        w = prior
    else:
        odds = log(prior/(1-prior))+evidence(*pooled)-evidence(*a)-evidence(*b)
        w = 1/(1+exp(-odds))
    return a,b,pooled,w


def nodes(stats, degree):
    from scipy.special import roots_jacobi
    k,n = stats
    grid,weights = roots_jacobi(degree,n-k-.5,k-.5)
    return list(zip((grid+1)/2,weights/weights.sum()))


def scenarios(a,b,pooled,w):
    if w:
        for p,h in nodes(pooled,3):
            yield w*h,p,p
    if w<1:
        for (p,h),(q,j) in product(nodes(a,2),nodes(b,2)):
            yield (1-w)*h*j,p,q


def expression(case):
    a,b,pooled,w = components(case)
    # Each sentence aggregates a batch. The pooled view is an alternative
    # hypothesis over both stamps and is never revised into its inputs.
    def point(stats, term, ids, mode):
        k,n = stats
        sentence = f'(Sentence ({term} (stv {k/n} {n/(n+1)})) ({ids}))'
        return f'(index-atom (STV.param {mode} {sentence}) 2)'

    def scalar(mode):
        left = point(a,'A','1',mode)
        right = point(b,'B','2',mode)
        shared = point(pooled,'Shared','1 2',mode)
        return (f'(let ${mode} {shared} (* (+ (* {w} ${mode}) (* {1-w} {left})) '
                f'(+ (* {w} ${mode}) (* {1-w} {right}))))')

    bindings = ' '.join(f'(Case {h:.80f} ((p ({1-x} {x})) (q ({1-y} {y}))))'
                        for h,x,y in scenarios(a,b,pooled,w))
    fs = ('((Param p ((A 2))) (Param q ((B 2))) '
          '(Factor ((A 2) (B 2) (Both 2)) (((1 0) (1 0)) ((1 0) (0 1)))))')
    return (f"(Estimates {scalar('Plugin')} {scalar('Jeffreys')} "
            f'(Infer.run {fs} Both 1 () Posterior ({bindings})))')


def interval(case):
    """Equal-tailed limits from a stream separate from the reference check."""
    import numpy as np
    a,b,pooled,w = components(case)
    rng = stream(case['id'],case['replicate'],'method-interval')
    n = rng.binomial(INTERVAL_DRAWS,w)
    def draw(stats,size):
        k,total = stats
        return rng.beta(k+.5,total-k+.5,size)
    both = draw(pooled,n)**2
    m = INTERVAL_DRAWS-n
    separate = draw(a,m)*draw(b,m)
    return np.quantile(np.concatenate((both,separate)),[.025,.975]).tolist()


def predict(execute,cases):
    answers = timed(execute,[expression(c) for c in cases],True)
    results = []
    for case,(_,answer) in zip(cases,answers):
        tag,plugin,jeffreys,posterior = answer
        if tag!='Estimates' or posterior[0]!='Moments':
            raise ValueError(f"invalid PeTTa output for {case['id']}")
        results.append(dict(plugin=dict(mean=plugin,variance=None,interval=None),
                            jeffreys=dict(mean=jeffreys,variance=None,interval=None),
                            propagated=dict(mean=posterior[1],variance=posterior[2],
                                            interval=interval(case))))
    return results


def collect(execute,output):
    from hashlib import sha256
    import json
    import numpy as np
    import scipy
    from .catalog import ROOT
    from .splits import write

    path = ROOT/'benchmarks/uncertainty-trials.jsonl'
    inputs = [json.loads(line) for line in path.read_text().splitlines()]
    for row in inputs:
        del row['truth']
    rows = {}
    for start in range(0,len(inputs),24):
        group = inputs[start:start+24]
        answers = predict(execute,group)
        rows.update({case['id']:answer for case,answer in zip(group,answers)})
        print(f'PeTTa uncertainty controls {len(rows)}/{len(inputs)}',flush=True)
    write(output,'uncertainty-predictions.json',dict(rows=rows, numpy=np.__version__,
          scipy=scipy.__version__,sha256=sha256(path.read_bytes()).hexdigest(),
          interval_draws=INTERVAL_DRAWS, uncertainty=dict(plugin=False,jeffreys=False,propagated=True)))
    from .uncertainty_scores import report
    report(ROOT/'benchmarks',output)
