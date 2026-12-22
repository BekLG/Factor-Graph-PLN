"""Section 11.2.5 independent reference regression cases."""
from math import log
from unittest import TestCase

from fgscale.importers import Model, SparseFactor, uai


def run():
    from evaluation.rational import enumerate_model
    check = TestCase()
    data = 'MARKOV 2 2 3 1 2 1 0 6 1 2 3 4 5 6'
    free = uai(data, 'tiny')
    observed = uai(data, 'tiny', '1 0 1')
    z, p = enumerate_model(observed)
    check.assertAlmostEqual(z, log(12))
    assert p == {'0':[0.,1.], '1':[1/6,1/3,.5]}
    sparse = Model('s', free.variables, [SparseFactor('f', ('0',), [((1,),2)])])
    z, p = enumerate_model(sparse)
    assert p == {'0':[0.,1.], '1':[1/3]*3}
    check.assertAlmostEqual(z, log(6))
    impossible = Model('s', sparse.variables, sparse.factors, [('0',0)])
    assert enumerate_model(impossible) == (float('-inf'), None)
    tiny = uai('MARKOV 1 2 2 1 0 1 0 2 1e-250 0 2 1e-250 1', 'underflow')
    check.assertAlmostEqual(enumerate_model(tiny)[0], 2*log(1e-250))
    with check.assertRaises(ValueError):
        enumerate_model(uai('MARKOV 21 '+'2 '*21+'0','large'))
    print('PASS imported rational enumeration and assignment budget')
    from evaluation.external import available, external
    for engine in ('pgmpy','libdai'):
        if not available(engine):
            print('SKIP optional', engine)
            continue
        for m in (free, observed):
            ans = external(engine, m, timeout=90)
            assert ans['status'] == 'exact', ans
            assert ans['source'] == engine and ans['version']
            expected, marginals = enumerate_model(m)
            for x, row in marginals.items():
                for a,b in zip(ans['rows'][x],row):
                    check.assertAlmostEqual(a,b,places=10)
            if engine == 'libdai':
                check.assertAlmostEqual(ans['ln_z'], expected, places=10)
            else:
                assert ans['ln_z'] is None
        assert external(engine, impossible)['status'] == 'unknown'
        print('PASS independent',engine,'asymmetric table and evidence')
    from evaluation.overlap import compare
    a = dict(source='a', version='1', precision='float64', status='exact',
             rows={'x':[0.,.5,.5]}, ln_z=0.)
    b = dict(a,source='b',rows={'x':[1e-8,.5-5e-9,.5-5e-9]},ln_z=1e-6)
    c = dict(a,source='c',rows={'x':[.2,.4,.4]},ln_z=None)
    report = compare([a,b,c])
    assert len(report) == 3 and report[0]['disagree'] == []
    assert report[1]['disagree'] == ['MAR'] and report[1]['variable'] == 'x'
    assert report[1]['ln_z_error'] is None
    assert compare([a,dict(b,ln_z=-1.01e-6)])[0]['disagree'] == ['PR']
    assert compare([a,dict(b,status='unknown')]) == []
    assert compare([a,dict(b,rows={})])[0]['disagree'] == ['MAR']
    print('PASS pairwise reference tolerances and incomplete output')
    from evaluation.oracle_run import collect
    with check.assertRaises(ValueError):
        collect({'split':'held-out','task':'MAR','status':'include'},free)
    try:
        import numpy
    except ImportError:
        return
    from evaluation.uai_tuning import solve
    from fgscale.importers import bif
    named = bif('variable A { type discrete [2] { y, n }; } probability (A) { table .3,.7; }', 'named')
    check.assertAlmostEqual(solve(named)[1]['A'][0], .3)
    from evaluation.reference_policy import select, for_input
    assert select([a,b], 'MAR', 'bp')['status'] == 'verified-exact'
    assert select([a,b], 'MAR', 'a')['status'] == 'single-exact'
    assert select([a,b], 'MAR', 'a')['source'] == 'b'
    assert select([a,c], 'MAR', 'bp')['status'] == 'quarantined'
    assert select([a,c], 'PR', 'bp')['status'] == 'single-exact'
    for status in ('approximate','unknown'):
        decision = select([dict(a,status=status)],'MAR','bp')
        assert decision['status'] == status and 'value' not in decision
    for candidate in ('libdai','libDAI:jtree',' LIBDAI '):
        decision = select([dict(a,source='libdai')], 'PR', candidate)
        assert decision['status']=='unknown' and 'value' not in decision
    with check.assertRaises(ValueError):
        select([a], 'PR', '')
    assert select([a,a],'MAR','bp')['status'] == 'single-exact'
    assert select([dict(a,ln_z=float('nan'))], 'PR', 'bp')['status']=='unknown'
    assert select([dict(a,rows={'x':[.8,.9]})], 'MAR', 'bp')['status']=='unknown'
    asia = for_input('asia.bif.gz','bp')
    assert asia['source']=='enumeration' and asia['status']=='verified-exact'
    check.assertAlmostEqual(asia['value']['dysp'][0],.4359706)
    assert for_input('asia.bif.gz','enumeration')['source']!='enumeration'
    assert for_input('nonexistent','bp')['status']=='unknown'
    print('PASS reference provenance, quarantine and self-scoring policy')
    from evaluation.catalog import ROOT
    from evaluation.reference_policy import decisions
    import json
    folder = ROOT/'benchmarks'
    inputs = json.loads((folder/'splits.json').read_text())['models']
    expected = {r['id'] for r in inputs if r['split']=='development'
                and r['status']=='include' and r['task'] in ('BIF','MAR','PR')}
    for engine in ('enumeration','pgmpy','libdai','numpy-ve'):
        mapped = dict(decisions(folder,engine+':variant'))
        assert set(mapped)==expected
        assert all(engine not in d.get('contributors',[]) and d.get('source')!=engine
                   for d in mapped.values())
    print('PASS candidate-specific exclusion on the full reference inventory')
