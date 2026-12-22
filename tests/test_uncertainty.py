"""Section 11.2.7 development controls."""
from unittest import TestCase


def run(execute):
    from evaluation.trials import fixed, batch
    check = TestCase()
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
