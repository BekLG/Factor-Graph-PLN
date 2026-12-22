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
    try:
        import numpy
    except ImportError:
        return
    from evaluation.uai_tuning import solve, Budget
    z, probabilities, order = solve(m)
    check.assertAlmostEqual(z, log(12))
    for actual, expected in zip(probabilities['1'], (2/12, 4/12, 6/12)):
        check.assertAlmostEqual(actual, expected)
    free = uai(data, 'free')
    z, p, _ = solve(free)
    check.assertAlmostEqual(z, log(21))
    check.assertAlmostEqual(p['0'][0], 9/21)
    check.assertAlmostEqual(p['1'][2], 11/21)
    with check.assertRaises(Budget):
        solve(free, limit=5)
    tiny = uai('MARKOV 3 2 2 2 2 1 0 1 1 2 0 1e-250 2 1e-250 0', 'tiny')
    z, p, _ = solve(tiny)
    check.assertAlmostEqual(z, 2*log(1e-250)+log(2))
    assert p['0'] == (0.,1.) and p['2'] == (.5,.5)
    zero = uai(data.replace('1 2 3 4 5 6','1 0 3 0 5 0'), 'zero', '1 0 1')
    assert solve(zero)[:2] == (float('-inf'), None)
    print('PASS bounded UAI tuning checks, structural zeros and ln Z')
    from evaluation.catalog import ROOT
    from zipfile import ZipFile
    for task in ('MAR','PR'):
        path = ROOT/'.datasets'/f'Tuning-{task}.zip'
        if path.exists():
            row = dict(id=path.name + '/' + task + '/Promedus_24.uai', task=task,
                       member=task+'/Promedus_24.uai', split='development', file=path.name)
            with ZipFile(path) as archive:
                req = Request.load(row,archive)
                z, p, order = solve(req.model)
                # Independent pyGMs junction-tree forward pass on the pinned instance.
                check.assertAlmostEqual(z, -13.497318928473792, places=10)
                check.assertAlmostEqual(p['172'][0], .9107650485755208, places=10)
                check.assertAlmostEqual(p['172'][1], .08923495142447929, places=10)
                if task == 'MAR':
                    assert len(req.read(req.write(p))) == 200
                else:
                    check.assertAlmostEqual(req.read(req.write(z)), z)
