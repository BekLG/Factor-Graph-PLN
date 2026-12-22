"""UAI competition adapter regression tests."""
from math import log
from unittest import TestCase

from fgscale.importers import uai


def run():
    from evaluation.uai_io import Request
    check = TestCase()
    data = 'MARKOV 2 2 3 1 2 1 0 6 1 2 3 4 5 6'
    m = uai(data, 'example', '1 0 1')
    mar = Request('MAR', m)
    assert mar.targets == ('1',)
    p = {'1': (.2, .3, .5)}
    assert mar.read(mar.write(p)) == {'0': (0.,1.), **p}
    for bad in ('PR\n0', 'MAR\n1 2 0 1', 'MAR\n2 2 1 0 3 .2 .3 .5',
                'MAR\n2 2 0 1 3 .2 .3 nan', 'MAR\n2 2 0 1 3 .2 .3 .6',
                'MAR\n2 2 0 1 3 -.1 .5 .6', mar.write(p)+' extra',
                'MAR\n2 2 0 1 2 .2 .8'):
        with check.assertRaises(ValueError):
            mar.read(bad)
    with check.assertRaises(ValueError):
        mar.write({})
    pr = Request('PR', m)
    assert pr.targets == ()
    check.assertAlmostEqual(pr.read('PR\n0\n-BEGIN-\n-2'), log(.01))
    check.assertAlmostEqual(float(pr.write(log(100)).split()[1]), 2.)
    for bad in ('PR\nnan', 'PR\ninf', 'PR\n1 2', 'PR\n0\n-BEGIN-'):
        with check.assertRaises(ValueError):
            pr.read(bad)
    with check.assertRaises(ValueError):
        Request('MPE', m)
    print('PASS UAI MAR cardinalities, state order, evidence and PR log10 results')
