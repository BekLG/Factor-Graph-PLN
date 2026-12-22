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
