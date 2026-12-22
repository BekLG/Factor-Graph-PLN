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
