"""Section 11.2.6 logic fixtures and vanilla PeTTa controls."""
from unittest import TestCase

from evaluation.catalog import ROOT


def run(execute):
    from evaluation.friends import rings, public, tiny
    check = TestCase()
    assert set(tiny()) == {'chain','diamond','recursive','duplicate','independent','fact'}
    data = ROOT/'.datasets'
    if (data/'02_more.html').exists():
        program, meta = public(data)
        assert '0.3::stress(X)' in program and len(meta['queries']) == 28
        assert len(meta['choices']) == 24 and len(meta['facts']) == 9
    try:
        import numpy
    except ImportError:
        pass
    else:
        rows = list(rings())
        assert len(rows)==150 and rows == list(rings())
        for r in rows:
            n = r['n']
            assert n in (4,8,16,32,64) and 0 <= r['replicate'] < 30
            edges = {tuple(e) for e in r['edges']}
            assert len(edges)==len(r['edges']) and all(x!=y for x,y in edges)
            assert all((x, x%n+1) in edges for x in range(1,n+1))
    print('PASS public and derived logic fixtures')
    from evaluation.premises import Premise, controls
    with check.assertRaises(TypeError):
        Premise(('A',), .6, stamp=1)
    for atom, confidence in [(('A',),None),(('A',),1.1),(('A)',),.4)]:
        with check.assertRaises(ValueError):
            Premise(atom,.6,confidence,1)
    fixtures = controls()
    assert fixtures['chain'][0][0].sentence() == '(Sentence (A (stv 0.6 0.5)) (1))'
    assert fixtures['retract'][0][0].terms == ('A','B')
    print('PASS explicit native STVs and premise identities')
    from evaluation.worlds import enumerate_queries
    expected = {'fact':{'a':.6},'chain':{'c':.336},'diamond':{'d':.6*(1-.2*.3)},
                'recursive':{'a':.3,'b':.06},'duplicate':{'b':.6},'independent':{'c':.84}}
    if 'numpy' in locals():
        for name, program in tiny().items():
            actual = enumerate_queries(program,name)
            assert actual.keys() == expected[name].keys()
            for atom, p in actual.items():
                check.assertAlmostEqual(p,expected[name][atom],places=12)
        print('PASS shared choices, duplicate proofs and recursive worlds')
    from evaluation.native_controls import native_run, classify
    assert classify([], False) == 'retrieval-miss'
    assert classify([], True) == 'inference-failure'
    if execute:
        observed = native_run(execute,False)
        assert observed['chain']['answer'] == [['stv',.35184,.046116],[1,2,3]]
        assert observed['diamond']['answer'] == observed['cycle']['answer'] == observed['chain']['answer']
        assert observed['duplicate']['answer'] == [['stv',.488,.18],[1,2]]
        assert observed['distinct']['answer'] == [['stv',.488,.24],[1,2,7]]
        assert observed['overlap']['status'] == 'ineligible'
        assert observed['unsupported']['status'] == observed['retract']['status'] == 'unsupported'
        assert observed['filtered']['status'] == 'retrieval-miss'
        assert observed['exhausted']['status'] == 'inference-failure'
        print('PASS native STVs, repeated IDs, overlap and missing proofs')
    from evaluation.translation import translate
    from fgscale.importers import bif, uai, logic
    source = """variable Rain { type discrete [2] { no, yes }; }
    variable Flood { type discrete [2] { no, yes }; }
    probability (Rain) { table .4,.6; }
    probability (Flood | Rain) { (no) .98,.02; (yes) .2,.8; }"""
    model = bif(source,'control')
    native = (Premise(('X0',),.6,.5,1),Premise(('X0','X1'),.8,.75,2))
    unary = uai('MARKOV 1 2 1 1 0 2 2 3','unary')
    fact = logic(tiny()['fact'],'fact')
    assert translate('BIF',model,native)['goal']=='X1'
    assert translate('MAR',unary,native[:1])['goal']=='X0'
    assert translate('ProbLog',fact,native[:1])['goal']=='X0'
    for task,m,ps in [('PR',unary,native), ('MAR',unary,()), ('BIF',model,()),
                      ('BIF',bif(source.replace('.98,.02','1,0'),'bad'),native),
                      ('ProbLog',logic(tiny()['diamond'],'d'),native),
                      ('MAR',unary,(Premise(('X0',),.5,.5,1),))]:
        rejection = translate(task,m,ps)
        assert rejection['status']=='unsupported' and rejection['reason']
    print('PASS native translation eligibility and unsupported requests')
    from evaluation.matched import validate_controls
    if execute:
        checks = validate_controls(execute)
        assert [r['task'] for r in checks] == ['BIF','BIF','BIF','MAR','ProbLog']
        for entry,expected in zip(checks,(.488,.02,.8,.6,.6)):
            check.assertAlmostEqual(entry['reference'],expected)
            if expected == .02:
                assert entry['native']==[] and entry['status']=='abstention'
            else:
                check.assertAlmostEqual(entry['native'][0][1],expected)
                assert entry['status']=='matched'
            check.assertAlmostEqual(entry['graph'],expected)
        print('PASS PeTTa strength and graph marginal versus rational enumeration')
