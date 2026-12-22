"""Two future successes with independent, tied or partially pooled parameters."""
import json

from .trials import COUNTS, batch, fixed, stream

PRIORS = {'independent':0., 'shared':1., 'correlated':.5}


def counts(batches):
    """Primitive ID is the batch prefix plus zero-based observation position."""
    unique = {}
    for item in batches:
        prefix, xs = item['prefix'], item['observations']
        if not prefix or not xs or any(x not in (0,1) for x in xs):
            raise ValueError('invalid evidence')
        if unique.setdefault(prefix,xs)!=xs:
            raise ValueError('conflicting evidence under one ID')
    if len(unique)!=2:
        raise ValueError('expected two distinct observation batches')
    return [(sum(xs),len(xs)) for xs in unique.values()]


def cases():
    for design,prior in PRIORS.items():
        for n in COUNTS:
            model = f'{design}-{n}'
            for rep in [None,*range(30)]:
                name = f'{model}-{"fixed" if rep is None else rep}'
                truth = None
                if rep is None:
                    xs,ys = fixed(n), fixed(n)
                else:
                    same = bool(stream(model,rep,'sharing').random()<prior)
                    a = batch(n,model+'/A',rep)
                    b = batch(n,model+'/B',rep,a['theta'] if same else None)
                    xs,ys = a['observations'], b['observations']
                    truth = dict(shared=same,theta=[a['theta'],b['theta']],
                                 q=a['theta']*b['theta'],future=[a['future'],b['future']])
                yield dict(id=name,design=design,n=n,replicate=rep,fixed=rep is None,
                           shared_prior=prior,truth=truth,
                           batches=[dict(prefix=name+'/A',observations=xs),
                                    dict(prefix=name+'/B',observations=ys)])


def freeze(output):
    output.mkdir(parents=True,exist_ok=True)
    with (output/'uncertainty-trials.jsonl').open('w') as f:
        for row in cases():
            f.write(json.dumps(row,sort_keys=True,separators=(',',':'))+'\n')
