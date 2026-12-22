"""Offline BIF workload regressions, plus pinned inputs when cached."""
from unittest import TestCase

from evaluation.catalog import ROOT
from fgscale.importers import uai

CACHE = ROOT / '.datasets'


def run():
    from evaluation.bayes import networks, joint
    check = TestCase()
    # Child declared first, three states, deterministic zero.
    tiny = uai('BAYES 2 3 2 2 2 1 0 1 1 6 1 0 0 0 .25 .75 2 .6 .4', 'tiny')
    z, p = joint(tiny)
    check.assertAlmostEqual(z, 1)
    check.assertAlmostEqual(p['0'][2], .3)
    check.assertAlmostEqual(p['1'][0], .6)
    if all((CACHE / f'{name}.bif.gz').exists() for name in ('asia','alarm')):
        asia, alarm = [m for _, m in networks(CACHE, 'development')]
        z, p = joint(asia)
        check.assertAlmostEqual(z, 1, places=12)
        # Given smoking, bronchitis and either are independent.
        both = .5*(.6*(.1+.9*.0104) + .3*(.01+.99*.0104))
        dysp = .1 + .7*.45 + .6*.064828 - .5*both
        expected = dict(asia=.01, tub=.0104, smoke=.5, lung=.055, bronc=.45,
                        either=.064828, xray=.11029004, dysp=dysp)
        assert p.keys() == expected.keys()
        for name, yes in expected.items():
            assert asia.domains[name] == ('yes','no')
            for value, ref in zip(p[name], (yes, 1-yes)):
                check.assertAlmostEqual(value, ref, places=12)
        assert len(alarm.variables) == 37 and max(map(len, alarm.domains.values())) == 4
        with check.assertRaises(ValueError):
            joint(alarm)
    print('PASS BIF joint enumeration and development networks')
    from evaluation.bayes import validate_network
    held = {'insurance':27, 'hailfinder':56, 'andes':223, 'pigs':441,
            'link':724, 'munin':1041}
    if all((CACHE / f'{name}.bif.gz').exists() for name in held):
        actual = {}
        for row, m in networks(CACHE, 'held-out'):
            assert row['split'] == 'held-out'
            actual[m.source.split('.')[0]] = len(m.variables)
            with check.assertRaises(ValueError):
                validate_network(dict(row, split='development'), m)
            with check.assertRaises(ValueError):
                validate_network(row, tiny)
        assert actual == held
    print('PASS held-out BIF roster and split isolation')
