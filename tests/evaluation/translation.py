"""A deliberately narrow set of identified native strength comparisons."""
from math import isclose

from fgscale.importers import Factor


def reject(reason):
    return dict(status='unsupported',reason=reason)


def translate(task, model, premises=()):
    if task=='PR':
        return reject('PLN.Query has no partition function')
    if not premises:
        return reject('no authored native confidence and evidence IDs')
    if len({(p.context,p.tick) for p in premises})!=1:
        return reject('mixed native snapshots')
    if len({p.stamp for p in premises})!=len(premises):
        return reject('overlapping primitive evidence')
    if any(len(states)!=2 for states in model.domains.values()):
        return reject('requires binary domains')
    fs = model.factors
    if not all(isinstance(f,Factor) for f in fs):
        return reject('unsupported sparse source')
    names = tuple(model.domains)
    if task=='MAR':
        if len(names)!=1 or len(fs)!=1 or fs[0].scope!=names or model.evidence:
            return reject('only an unobserved unary potential is supported')
        weights = fs[0].values
        scale = max(weights)
        if not scale:
            return reject('zero mass')
        p = (weights[1]/scale)/sum(v/scale for v in weights)
        expected = [(('X0',),p)]
    elif task=='ProbLog':
        if (len(fs)!=2 or len(names)!=2 or model.evidence or model.queries!=names[1:]
                or not names[0].startswith('@choice') or fs[0].scope!=names[:1]
                or fs[1].scope!=names or fs[1].values!=(1,0,0,1)):
            return reject('requires one ground Bernoulli choice and its direct query')
        expected = [(('X0',),fs[0].values[1])]
    elif task=='BIF':
        by_child = {f.child:f for f in fs}
        if (len(names)!=2 or set(by_child)!=set(names) or len(fs)!=2
                or by_child[names[0]].scope!=names[:1] or by_child[names[1]].scope!=names):
            return reject('requires a root followed by one child')
        root, child = (by_child[x].values for x in names)
        if child[:2]!=(.98,.02) or abs(sum(child[2:])-1)>1e-12 or abs(sum(root)-1)>1e-12:
            return reject('conditional rows incompatible with native modus ponens')
        obs = dict(model.evidence)
        if names[1] in obs:
            return reject('reverse inference unsupported')
        expected = [(('X0',),obs.get(names[0],root[1])), (('X0','X1'),child[3])]
    else:
        return reject('unknown reasoning task')
    if len(expected)!=len(premises) or any(
            p.terms!=terms or not isclose(p.strength,s,rel_tol=0,abs_tol=1e-12)
            for p,(terms,s) in zip(premises,expected)):
        return reject('authored premises do not match source semantics')
    return dict(status='supported',goal=expected[-1][0][-1],target=names[-1],
                quantity='state-1 probability',state=1)
