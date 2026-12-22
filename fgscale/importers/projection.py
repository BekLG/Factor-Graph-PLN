"""Convert the ordered representation to Factor/Sparse records for PeTTa."""
from itertools import product
from .model import SparseFactor


def nested(values, shape):
    def axis(i):
        if i == len(shape):
            return next(values)
        return [axis(i+1) for _ in range(shape[i])]
    return axis(0)


def project(model, layout):
    if layout not in ('auto','sparse','dense'):
        raise ValueError('unknown layout')
    output = []
    seen = set()
    for f in model.factors:
        sparse = isinstance(f,SparseFactor)
        scope = f.scope or (model.variables[0].name,)
        seen.update(scope)
        shape = tuple(len(model.domains[x]) for x in scope)
        axes = [[model.symbols[x],n] for x,n in zip(scope,shape)]
        # Solver records require a nonempty scope. Broadcast a scalar without
        # changing the mass of any assignment.
        if not f.scope:
            weight = dict(f.entries).get((),0.) if sparse else f.values[0]
            values = (weight,)*shape[0]
            sparse = False
        elif not sparse:
            values = f.values
        coords = product(*(range(n) for n in shape))
        if layout=='sparse' or (layout=='auto' and sparse):
            items = f.entries if sparse else zip(coords,values)
            output.append(['Sparse',axes,[[list(key),w] for key,w in items if w]])
        else:
            if sparse:
                mapping = dict(f.entries)
                values = (mapping.get(key,0.) for key in coords)
            output.append(['Factor',axes,nested(iter(values),shape)])
    for x,states in model.domains.items():
        if x not in seen:
            output.append(['Factor',[[model.symbols[x],len(states)]],[1.]*len(states)])
    for x,i in model.evidence:
        n = len(model.domains[x])
        output.append(['Factor',[[model.symbols[x],n]],[int(j==i) for j in range(n)]])
    return output
