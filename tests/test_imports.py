"""Offline regression tests for Section 11.2.2."""
from unittest import TestCase


def run(execute):
    from fgscale.importers import Model, Variable, Factor
    check = TestCase()
    a = Variable('weather', ('wet','dry'))
    b = Variable('color', ('red','blue','green'))
    f = Factor('r1', ('color','weather'), (1,2,3,4,5,6))
    model = Model('demo', (a,b), (f,), (('weather',1),))
    assert model.source == 'demo' and model.factors[0].source == 'r1'
    assert model.shape(f) == (3,2) and model.domains['color'][1] == 'blue'
    with check.assertRaises(ValueError):
        Model('demo',(a,a),(f,))
    with check.assertRaises(ValueError):
        Model('demo',(a,b),(f,f))
    with check.assertRaises(ValueError):
        Variable('weather', ('wet','wet'))
    print('PASS ordered variables, factor provenance and evidence')
