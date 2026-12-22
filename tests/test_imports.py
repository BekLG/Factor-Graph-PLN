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
    from fgscale.importers import SparseFactor
    from fgscale.sparse import LogGraph
    from test_elimination import evaluate
    from audit import render
    from validation import compare
    # A,B binary, C ternary. Observing A=1 selects the last six coordinates.
    m = uai('MARKOV 3 2 2 3 1 3 0 1 2 12 1 0 0 0 1 0 0 0 1 1 0 0',
            'deterministic','1 0 1')
    dense, sparse = m.project('dense'), m.project('sparse')
    assert dense[0][2][1][0] == [0,0,1] and len(sparse[0][2])==4
    for inputs in (dense,sparse):
        beliefs=LogGraph(inputs).solve(rate=1)[-1]
        compare(beliefs[-1][2],[.5,0,.5],'three-state marginal')
    if execute:
        result, = evaluate(execute, f'(Fast.batch {render([dense,sparse])} 150 0.000000000001 1.0)')
        compare(result[0],result[1],'PeTTa dense/sparse parity')
        compare(result[1][-1][-1][2],[.5,0,.5],'PeTTa evidence')
    states=tuple(map(str,range(10000)))
    big=Model('sparse',(Variable('a',states),Variable('b',states)),
              (SparseFactor('s',('a','b'),(((2,3),4.),)),))
    assert big.project()[0][2]==[[[2,3],4.]]
    print('PASS sparse projection, evidence and three-state factors')
