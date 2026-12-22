"""Primary MAR scoring checks on paired deterministic development fixtures."""
from collections import defaultdict
from math import fsum, isclose
from statistics import mean

from hashlib import sha256


def valid(row):
    return bool(row) and all(0<=p<=1 for p in row) and abs(fsum(row)-1)<=1e-8


def success(result, reference):
    """Status ok requires an accepted solver termination within both budgets."""
    if not reference or not all(valid(row) for row in reference.values()):
        raise ValueError('invalid exact reference')
    rows = result.get('rows')
    if result['status']!='ok' or not rows or rows.keys()!=reference.keys():
        return 0
    errors = []
    for name,p in reference.items():
        q = rows[name]
        if not valid(q) or len(q)!=len(p):
            return 0
        errors.append(.5*fsum(abs(a-b) for a,b in zip(p,q)))
    tv = mean(errors)
    return int(tv<=.01 or isclose(tv,.01,rel_tol=0.,abs_tol=1e-15))


def comparison(requests):
    """One row per model/evidence ID, with one list of five attempts per arm."""
    if len({r['id'] for r in requests})!=len(requests):
        raise ValueError('duplicate request')
    missing = sorted(r['id'] for r in requests if r['reference'] is None)
    absent = sorted(r['id'] for r in requests if r['left'] is None or r['right'] is None)
    result = dict(scheduled=len(requests),referenced=len(requests)-len(missing),
                  missing=missing,absent=absent,effect=None,interval=None)
    if absent or not result['referenced']:
        return dict(result,status='incomplete' if absent else 'unreferenced')
    variants = defaultdict(list)
    families = {}
    unstable = 0
    for row in requests:
        if row['reference'] is None:
            continue
        if any(len(row[arm])!=5 for arm in ('left','right')):
            raise ValueError('expected five paired repetitions')
        wins = [sum(success(a,row['reference']) for a in row[arm]) for arm in ('left','right')]
        unstable += any(0<w<5 for w in wins)
        model = row['model']
        family = row.get('family') or model
        if families.setdefault(model,family)!=family:
            raise ValueError('inconsistent model family')
        variants[model].append(int(wins[0]>=3)-int(wins[1]>=3))
    effects = {m:mean(v) for m,v in variants.items()}
    grouped = defaultdict(list)
    for m,x in effects.items():
        grouped[families[m]].append(x)
    n = len(grouped)
    result.update(status='ok',effect=mean(effects.values()),unstable=unstable,
                  clusters=n,by_model=effects,range=[min(effects.values()),max(effects.values())])
    if n>=10:
        import numpy as np
        # Resample whole families, keeping equal weight per model within a draw.
        groups = [grouped[k] for k in sorted(grouped)]
        totals = np.array([fsum(g) for g in groups])
        sizes = np.array([len(g) for g in groups])
        seed = sha256(b'1977|MAR|families|0|paired-bootstrap').digest()[:8]
        rng = np.random.Generator(np.random.PCG64(int.from_bytes(seed,'big')))
        draws = rng.integers(n,size=(10000,n))
        estimates = totals[draws].sum(axis=1)/sizes[draws].sum(axis=1)
        result['interval'] = np.quantile(estimates,[.025,.975]).tolist()
    return result
