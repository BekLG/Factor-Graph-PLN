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
    from fgscale.importers import bif, uai, logic
    wet = """network rain {}
    variable W { type discrete [2] { wet, dry }; }
    variable F { type discrete [2] { no, yes }; }
    probability (F | W) { (dry) .9,.1; (wet) .2,.8; }
    probability (W) { table .4,.6; }"""
    m = bif(wet, 'rain.bif')
    assert m.factors[0].scope == ('W','F') and m.factors[0].values == (.2,.8,.9,.1)
    with check.assertRaises(ValueError):
        bif(wet.replace('(dry)','(wet)'), 'duplicate')
    m = uai('MARKOV 2 2 2 1 2 1 0 4 0 2 3 0', 'tiny', '1 0 1')
    assert m.factors[0].scope == ('1','0') and m.evidence == (('0',1),)
    assert m.factors[0].values == (0,2,3,0)
    with check.assertRaises(ValueError):
        uai('MARKOV 1 2 1 1 0 2 1', 'truncated')
    m = logic('0.3::a. b :- a. a :- b. c :- c. query(b). query(c).','cycle')
    assert m.queries == ('b','c')
    assert sum(f.values==(.7,.3) for f in m.factors)==1
    with check.assertRaises(ValueError):
        logic('0.2::a; 0.8::b. query(a).','unsupported')
    print('PASS BIF labels, UAI scope order, evidence and positive logic syntax')
