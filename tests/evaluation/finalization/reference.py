"""Binary factor references. Models have at most 18 variables in this audit."""
from fractions import Fraction
from itertools import product
from math import isfinite, prod, sqrt
from statistics import mean, median

import numpy as np


def validate(fs,goal):
    names = set()
    for tag,axes,t in fs:
        scope = [x for x,n in axes]
        if (tag!='Factor' or not scope or len(set(scope))!=len(scope)
                or any(n!=2 or not isinstance(x,str) for x,n in axes)):
            raise ValueError('invalid binary factor')
        arr = np.asarray(t)
        if (arr.shape!=(2,)*len(scope) or arr.dtype.kind not in 'iuf'
                or not np.isfinite(arr).all() or (arr<0).any()):
            raise ValueError('invalid potential')
        names.update(scope)
    if goal not in names or len(names)>18:
        raise ValueError('missing query or enumeration bound')
    return sorted(names)


def eliminate(fs,goal):
    """Exact sum-product over rational decimal entries, eliminating low-degree axes first."""
    tables = []
    for _,axes,values in fs:
        scope = tuple(x for x,_ in axes)
        def entries(t,n):
            if n:
                for child in t:
                    yield from entries(child,n-1)
            else:
                yield Fraction(str(t))
        tables.append((scope,dict(zip(product((0,1),repeat=len(scope)),entries(values,len(scope)),
                                      strict=True))))
    pending = {x for scope,_ in tables for x in scope}-{goal}
    while pending:
        def adjacent(x):
            return {v for scope,_ in tables if x in scope for v in scope}
        x = min(pending,key=lambda v:(len(adjacent(v)),v))
        pending.remove(x)
        rest = tuple(sorted(adjacent(x)-{x}))
        part = [(s,t) for s,t in tables if x in s]
        tables = [(s,t) for s,t in tables if x not in s]
        out = {}
        for key in product((0,1),repeat=len(rest)):
            a = dict(zip(rest,key))
            out[key] = 0
            for state in (0,1):
                a[x] = state
                out[key] += prod(t[tuple(a[v] for v in scope)] for scope,t in part)
        tables.append((rest,out))
    return [prod(t[(i,) if scope else ()] for scope,t in tables) for i in (0,1)]


def enumerate_support(fs,names,goal):
    # A separate bit-indexed dense enumeration. Count support without products.
    states = np.arange(1<<len(names))
    bits = {v:(states>>i)&1 for i,v in enumerate(names)}
    support = np.ones(len(states),bool)
    weights = np.ones(len(states))
    with np.errstate(under='ignore'):
        for _,axes,t in fs:
            column = np.asarray(t)[tuple(bits[v] for v,_ in axes)]
            support &= column>0
            weights *= column
    z = float(weights.sum())
    return int(support.sum()),z,float(weights[bits[goal]==1].sum()/z) if z else None


def exact(fs,goal):
    names = validate(fs,goal)
    count,fz,fp = enumerate_support(fs,names,goal)
    mass = eliminate(fs,goal)
    z = sum(mass)
    p = float(mass[1]/z) if z else None
    if bool(z)!=bool(count) or (fz>1e-280 and abs(fp-p)>1e-11):
        raise ValueError('independent reference mismatch')
    return dict(supported=count,float_z=fz,rational_z=str(z),float_probability=fp,
                exact_probability=p,exact_defined=bool(z),nodes=len(names))


def compare(before,old_state,score,state,truth,threshold=.5):
    """Raw score crossings include last iterates. Decisions require convergence and support."""
    for v in (before,score,truth,threshold):
        if v is not None and (not isfinite(v) or not 0<=v<=1):
            raise ValueError('invalid probability')
    defined = truth is not None
    old_ok = old_state=='Converged'
    ok = state=='Converged'
    valid = defined and ok and score is not None
    updated = score>=threshold if valid else None
    exact_decision = truth>=threshold if defined else None
    diff = score-truth if defined and score is not None else None
    status = ('undefined_posterior' if not defined else 'unsupported_representation'
              if state=='Unsupported' else 'no_result' if score is None else
              'nonconvergence' if not ok else 'accepted' if updated else 'rejected')
    return dict(baseline_score=before,baseline_converged=old_ok,
                baseline_decision=before>=threshold if old_ok and defined and before is not None else None,
                updated_score=score,updated_decision=updated,updated_converged=ok,
                solver_status=state,reference_status='defined' if defined else 'undefined_posterior',
                classification=status,decision_valid=valid,exact_probability=truth,exact_defined=defined,
                exact_decision=exact_decision,signed_error=diff,
                exact_tie=truth==threshold if defined else None,
                near_cutoff=abs(score-threshold)<=1e-8 if score is not None else None,
                absolute_error=abs(diff) if diff is not None else None,
                crossed_baseline_threshold=((before>=threshold)!=(score>=threshold)
                                            if before is not None and score is not None else None),
                disagrees_with_exact_decision=updated!=exact_decision if valid else None)


def summarize(rows):
    defined = [r for r in rows if r['exact_defined']]
    valid = [r for r in rows if r['decision_valid']]
    errors = [r['signed_error'] for r in valid]
    wrong = [r for r in valid if r['disagrees_with_exact_decision']]
    missing = sum(r['updated_score'] is None for r in defined)
    n = len(defined)
    return dict(n=len(rows),defined=n,undefined=len(rows)-n,converged=len(valid),
                convergence_rate=len(valid)/n if n else None,missing=missing,
                missing_rate=missing/n if n else None,disagreements=len(wrong),
                false_accept=sum(r['updated_decision'] for r in wrong),
                false_reject=sum(not r['updated_decision'] for r in wrong),
                agreement=1-len(wrong)/len(valid) if valid else None,
                mae=mean(map(abs,errors)) if errors else None,
                median_abs=median(map(abs,errors)) if errors else None,
                max_abs=max(map(abs,errors),default=None),
                rmse=sqrt(mean(e*e for e in errors)) if errors else None,
                bias=mean(errors) if errors else None,
                undefined_converged=sum(r['updated_converged'] and not r['exact_defined'] for r in rows))
