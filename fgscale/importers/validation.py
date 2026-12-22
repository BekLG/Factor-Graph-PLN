"""Model checks that leave original probabilities and structural zeros intact."""
from decimal import Decimal
from graphlib import TopologicalSorter
from math import fsum, isfinite, prod

from .model import SparseFactor


def weight(token):
    value = float(token)
    if value == 0 and token not in ('0','0.0') and Decimal(token):
        raise ValueError(f'weight underflows float64: {token}')
    return value


def check_weights(values, conditional):
    if any(not isfinite(w) or w<0 or (conditional and w>1) for w in values):
        raise ValueError('invalid potential or probability')


def validate(model):
    if len(dict(model.evidence)) != len(model.evidence):
        raise ValueError('duplicate evidence variable')
    for name,i in model.evidence:
        if (name not in model.domains or type(i) is not int
                or not 0 <= i < len(model.domains[name])):
            raise ValueError('invalid evidence assignment')
    dependencies = {}
    for factor in model.factors:
        shape = model.shape(factor)
        child = factor.child
        if child is not None:
            if not shape or child != factor.scope[-1] or child in dependencies:
                raise ValueError('expected unique child on the last axis')
            dependencies[child] = factor.scope[:-1]
        if isinstance(factor,SparseFactor):
            entries = dict(factor.entries)
            if len(entries)!=len(factor.entries):
                raise ValueError('duplicate sparse entry')
            check_weights(entries.values(),child is not None)
            grouped = {}
            for indices,w in factor.entries:
                if len(indices)!=len(shape) or any(
                        type(i) is not int or not 0<=i<n for i,n in zip(indices,shape)):
                    raise ValueError('invalid sparse coordinate')
                if child is not None:
                    grouped.setdefault(indices[:-1],[]).append(w)
            if child is not None and len(grouped)!=prod(shape[:-1]):
                raise ValueError('missing conditional row')
            rows = grouped.values()
        else:
            values = factor.values
            if len(values)!=prod(shape):
                raise ValueError(f'factor {factor.source}: wrong table dimensions')
            check_weights(values,child is not None)
            if child is None:
                continue
            k = shape[-1]
            rows = (values[i:i+k] for i in range(0,len(values),k))
        if any(abs(fsum(row)-1)>1e-6 for row in rows):
            raise ValueError(f'factor {factor.source}: row sum outside tolerance')
    if dependencies:
        TopologicalSorter(dependencies).prepare()
