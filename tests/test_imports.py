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
    for invalid in ('MARKOV 1 2 1 1 0 1 1', 'MARKOV 1 2 1 1 0 2 -1 1',
                    'MARKOV 1 2 1 1 0 2 nan 0', 'BAYES 1 2 1 1 0 2 .7 .2',
                    'BAYES 2 2 2 2 2 1 0 2 0 1 4 1 0 0 1 4 1 0 0 1',
                    'MARKOV 1 2 1 1 0 2 1e-500 1'):
        with check.assertRaises(ValueError):
            uai(invalid,'bad')
    for obs in ('1 1 0','1 0 -1','1 0 2','2 0 0 0 1'):
        with check.assertRaises(ValueError):
            uai('MARKOV 1 2 1 1 0 2 1 1','invalid evidence',obs)
    with check.assertRaises(ValueError):
        Model('child first',(a,b),(Factor('bad',('weather','color'),(1.,0.,0.)*2,'weather'),))
    for coordinates in [(((0,),1.),((0,),1.)), (((-1,),1.),), (((2,),1.),), (((),1.),)]:
        with check.assertRaises(ValueError):
            Model('bad',(a,),(SparseFactor('s',('weather',),coordinates),))
    with check.assertRaises(ValueError):
        bif(wet.replace('.4,.6','.2,.6'),'not normalized')
    assert bif(wet.replace('.4,.6','.4000001,.6'),'rounding').factors[-1].values[0]==.4000001
    # Hard evidence can contradict the model. Preserve zero mass and report it.
    from audit import enumerate_joint
    impossible=uai('MARKOV 1 2 1 1 0 2 2 0','zero','1 0 1')
    assert enumerate_joint(impossible.project())==(0,None)
    assert impossible.project()[0][2]==[2,0]
    # Reversed scopes and parent order have different semantics on unequal axes.
    ternary=uai('MARKOV 2 2 3 1 2 1 0 6 1 2 3 4 5 6','axis')
    assert ternary.project()[0][2]==[[1,2],[3,4],[5,6]]
    tiny=uai('MARKOV 1 2 1 1 0 2 1e-250 2e-250','tiny')
    assert tiny.factors[0].values==(1e-250,2e-250)
    print('PASS dimensions, CPT direction, probability checks and zero mass')
    size=1000
    generated=Model('tiny weights', [Variable(str(i),('0','1')) for i in range(size)],
                    [Factor(str(i),(str(i),),(1e-250,2e-250)) for i in range(size)])
    assert all(abs(p[1]-2/3)<1e-12 for _,_,p in
               LogGraph(generated.project('sparse')).solve(rate=1)[-1])
    with check.assertRaises(ValueError):
        logic('a. query(a). query(absent).','unknown query')
    print('PASS large tiny-weight graph and missing query rejection')
    from evaluation.import_check import align
    # Foreign axes [B,A] must become [A,B] before comparison.
    assert list(align(('A','B'),(2,3),('B','A'),[1,4,2,5,3,6]))==[1,2,3,4,5,6]
    with check.assertRaises(ValueError):
        list(align(('A','B'),(2,3),('B','C'),[1,4,2,5,3,6]))
    from evaluation.import_check import compare_uai
    from types import SimpleNamespace
    pedigree=uai('MARKOV 3 2 2 2 1 3 1 0 2 8 1 0 .5 .5 .5 .5 .1 .9','pedigree')
    class Table:
        shape=(2,2,2)
        def ravel(self):
            return [1,0,.5,.5,.5,.5,.1,.9]
    ref=SimpleNamespace(vars=(0,1,2),table=Table())
    assert compare_uai(pedigree,[ref])==(8,0)
    ref.vars=(2,0,1)
    with check.assertRaises(ValueError):
        compare_uai(pedigree,[ref])
