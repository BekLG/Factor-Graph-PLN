"""Section 11.2.7 development controls."""
from unittest import TestCase


def run(execute):
    from evaluation.trials import fixed, batch
    check = TestCase()
    score_checks(check)
    controls = [fixed(n) for n in (2,10,100)]
    assert [sum(xs)/len(xs) for xs in controls] == [.5]*3
    with check.assertRaises(ValueError):
        fixed(3)
    try:
        import numpy as np
    except ImportError:
        return
    a = batch(10,'test',0)
    assert a == batch(10,'test',0) and a != batch(10,'test',1)
    assert len(a['observations'])==10 and set(a['observations']) <= {0,1}
    assert 0 < a['theta'] < 1 and a['future'] in (0,1)
    assert batch(10,'test',0,theta=0.)['observations']==[0]*10
    assert batch(10,'test',0,theta=1.)['future']==1
    print('PASS fixed strength and reproducible Beta-Bernoulli trials')
    from evaluation.dependence import cases, counts
    rows = list(cases())
    assert len(rows)==279 and len({r['id'] for r in rows})==279
    for r in rows:
        left,right = r['batches']
        assert left['prefix'] != right['prefix']
        assert all(n==r['n'] for k,n in counts(r['batches']))
        if r['design']=='shared':
            if not r['fixed']:
                assert r['truth']['theta'][0]==r['truth']['theta'][1]
            assert r['shared_prior']==1
        if r['design']=='correlated':
            assert r['shared_prior']==.5
        if r['fixed']:
            assert counts(r['batches'])==[(r['n']//2,r['n'])]*2
            assert r['truth'] is None
    sample = rows[0]['batches']
    assert counts(sample+[sample[0]])==counts(sample)
    with check.assertRaises(ValueError):
        counts(sample+[dict(sample[0],observations=[1,1])])
    assert {r['truth']['shared'] for r in rows if r['design']=='correlated' and not r['fixed']}=={True,False}
    print('PASS independent, shared and correlated provenance')
    from evaluation.second_order import reference, simulate
    fixed_rows = {(r['design'],r['n']):r for r in rows if r['fixed']}
    def ref(design,n=2):
        return reference(counts(fixed_rows[design,n]['batches']), fixed_rows[design,n]['shared_prior'])
    separate, shared, mixed = [ref(d) for d in ('independent','shared','correlated')]
    check.assertAlmostEqual(separate['mean'],.25)
    check.assertAlmostEqual(separate['variance'],(5/16)**2-1/16)
    check.assertAlmostEqual(shared['mean'],7/24)
    check.assertAlmostEqual(shared['variance'],33/256-(7/24)**2)
    check.assertAlmostEqual(mixed['sharing'],.6)
    check.assertAlmostEqual(mixed['mean'],.275)
    assert ref('shared',100)['variance'] < shared['variance']
    assert ref('independent',100)['mean'] == separate['mean']
    assert ref('independent',100)['variance'] < separate['variance']
    mc = simulate(fixed_rows['correlated',2])
    assert mc == simulate(fixed_rows['correlated',2])
    for key in ('mean','variance'):
        assert 0 < mc[key+'_se'] and abs(mc[key]-mixed[key]) < 6*mc[key+'_se']
    assert 0 < mc['interval'][0] < mc['mean'] < mc['interval'][1] < 1
    print('PASS analytic posterior moments and independent sampling errors')
    try:
        import scipy
    except ImportError:
        return
    from evaluation.propagate import predict
    if execute:
        sample_cases = [fixed_rows[d,2] for d in ('independent','shared','correlated')]
        sample_cases.append(next(r for r in rows if not r['fixed'] and r['n']==10))
        predictions = predict(execute,sample_cases)
        for r,result in zip(sample_cases,predictions):
            expected = reference(counts(r['batches']),r['shared_prior'])
            check.assertAlmostEqual(result['jeffreys']['mean'],expected['collapsed'])
            check.assertAlmostEqual(result['propagated']['mean'],expected['mean'])
            check.assertAlmostEqual(result['propagated']['variance'],expected['variance'])
            assert result['plugin']['variance'] is None
            assert result['jeffreys']['interval'] is None
            low,high = result['propagated']['interval']
            assert 0 <= low < high <= 1
        assert predictions[0]['plugin']['mean']==.25
        assert predictions[1]['jeffreys']['mean']==.25
        print('PASS PeTTa scalar, Jeffreys and propagated second moments')


def score_checks(check):
    from evaluation.uncertainty_scores import calibration, interval_stats, analyse
    cal = calibration([0.,.25,1.],[0,1,1])
    check.assertAlmostEqual(cal['brier'],.75**2/3)
    check.assertAlmostEqual(cal['ece'],.25)
    assert [x['count'] for x in cal['bins']]==[1,0,1,0,0,0,0,0,0,1]
    with check.assertRaises(ValueError):
        calibration([.2],[])
    with check.assertRaises(ValueError):
        calibration([float('nan')],[1])
    with check.assertRaises(ValueError):
        interval_stats([[.8,.2]],[.5])
    stats = interval_stats([[.1,.6],[.1,.2]],[.1,.9])
    check.assertAlmostEqual(stats['coverage'],.5)
    check.assertAlmostEqual(stats['width'],.3)
    from evaluation.catalog import ROOT
    report = analyse(ROOT/'benchmarks',ROOT/'benchmarks')
    assert report['all']['n']==270 and len(report['controls'])==9
    assert report['all']['plugin']['variance_mae'] is None
    assert report['all']['jeffreys']['interval'] is None
    assert report['all']['propagated']['variance_mae'] < 1e-12
    assert report['by_design']['independent']['jeffreys']['mean_mae']<1e-12
    assert report['by_design']['shared']['jeffreys']['mean_mae']>0
    check.assertAlmostEqual(report['controls']['shared-2-fixed']['covariance'],1/24)
    print('PASS uncertainty calibration, interval coverage and mean substitution loss')
