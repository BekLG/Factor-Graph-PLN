"""Adapt the existing decimal-rational audit enumerator to imported models."""
from math import log, prod

from audit import enumerate_joint


def enumerate_model(model):
    if prod(map(len, model.domains.values())) > 1_000_000:
        raise ValueError('joint exceeds 1000000 assignments')
    mass, rows = enumerate_joint(model.project('dense'))
    if not mass:
        return float('-inf'), None
    # Taking log(float(mass)) first can underflow even on one variable.
    ln_z = log(mass.numerator) - log(mass.denominator)
    return ln_z, {x:rows[symbol] for x,symbol in model.symbols.items()}
