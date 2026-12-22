"""Small development controls for observation handling, outside timed replicates."""
from dataclasses import replace

from .bayes import joint


def observe(model, reports):
    reports = list(reports)
    observed = {}
    conflict = False
    for name, state in reports:
        if name not in model.domains:
            raise ValueError(f'unknown observation {name}')
        if state is None:
            continue
        if type(state) is not int or not 0 <= state < len(model.domains[name]):
            raise ValueError(f'invalid state for {name}')
        if observed.setdefault(name, state) != state:
            conflict = True
    targets = [x for x in model.domains if x not in observed]
    case = dict(reports=reports, targets=targets, marginals=None, mass=None)
    if conflict:
        return dict(case, status='contradictory-evidence')
    mass, p = joint(replace(model, evidence=tuple(observed.items())))
    if mass == 0:
        return dict(case, status='impossible-evidence', mass=0.)
    return dict(case, status='ok', mass=mass, marginals={x:p[x] for x in targets})


def asia_cases(model):
    return {
        'missing': observe(model, [('smoke',0), ('lung',None)]),
        'contradiction': observe(model, [('smoke',0), ('smoke',1)]),
        # The deterministic OR cannot be false if lung cancer is present.
        'impossible': observe(model, [('lung',0), ('either',1)]),
    }
