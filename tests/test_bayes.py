"""Offline BIF workload regressions, plus pinned inputs when cached."""
import json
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
    from evaluation.bif_requests import requests, generate
    path = ROOT / 'benchmarks/bif.jsonl'
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(rows) == 240
    assert len({(r['id'], r['replicate']) for r in rows}) == 240
    for r in rows:
        n = len(r['order'])
        assert sorted(r['order']) == list(range(n))
        assert len(r['states']) == n
        assert r['counts'] == sorted({0,n//10,3*n//10})
    if (CACHE/'asia.bif.gz').exists() and (CACHE/'alarm.bif.gz').exists():
        for row, model in networks(CACHE, 'development'):
            frozen = [r for r in rows if r['id'] == model.source]
            try:
                import numpy
            except ImportError:
                pass  # Replay needs no third-party packages.
            else:
                assert list(generate(row, model)) == frozen
            for r in frozen:
                assert all(0 <= v < len(x.states) for x,v in zip(model.variables, r['states']))
                if model.source == 'asia.bif.gz':
                    s = dict(zip(model.domains, r['states']))
                    assert s['either'] == min(s['tub'], s['lung'])
                previous = ()
                for k in r['counts']:
                    for mode in ('single','all'):
                        steps = requests(model, r, k, mode)
                        base, warm, add, retract = steps
                        assert [x.phase for x in steps] == ['fresh','warm','add','retract']
                        assert base.problem == warm.problem == retract.problem
                        obs, targets = base.problem
                        assert obs[:len(previous)] == previous and len(obs) == k
                        assert add.evidence[:-1] == obs
                        updated = add.evidence[-1][0]
                        assert updated == model.variables[r['order'][k]].name
                        last = model.variables[r['order'][-1]].name
                        assert last in targets and last != updated
                        expected = tuple(x for x in model.domains if x not in dict(obs))
                        assert targets == ((last,) if mode == 'single' else expected)
                        assert add.targets == tuple(x for x in targets if x != updated)
                        assert add.fresh().problem == add.problem
                        assert retract.fresh().problem == base.problem
                    previous = obs
    print('PASS BIF seeded evidence, paired targets, additions and retractions')
    from evaluation.bif_cases import observe, asia_cases
    # Offline control with a known update and retraction, even without the BIF cache.
    tiny_record = dict(id='tiny', states=[2,1], order=[1,0], counts=[0])
    base, warm, add, retract = requests(tiny, tiny_record, 0, 'all')
    answers = [observe(tiny, req.evidence) for req in (base, warm, add, retract)]
    assert answers[0] == answers[1] == answers[3]
    check.assertAlmostEqual(answers[0]['marginals']['0'][2], .3)
    check.assertAlmostEqual(answers[2]['marginals']['0'][2], .75)
    with check.assertRaises(ValueError):
        requests(tiny, dict(tiny_record, order=[1,1]), 0, 'single')
    missing = observe(tiny, [('1',None), ('0',2)])
    assert missing['targets'] == ['1'] and missing['status'] == 'ok'
    check.assertAlmostEqual(missing['mass'], .3)
    assert observe(tiny, [('0',1), ('0',2)])['status'] == 'contradictory-evidence'
    zero = observe(tiny, [('1',0), ('0',2)])
    assert zero['status'] == 'impossible-evidence' and zero['mass'] == 0
    assert zero['marginals'] is None
    with check.assertRaises(ValueError):
        observe(tiny, [('1',2)])
    with check.assertRaises(ValueError):
        observe(tiny, [('unknown',None)])
    if (CACHE/'asia.bif.gz').exists():
        asia = next(networks(CACHE, 'development'))[1]
        cases = json.loads((ROOT/'benchmarks/bif.json').read_text())['networks'][asia.source]['cases']
        assert json.loads(json.dumps(asia_cases(asia))) == cases
        assert cases['missing']['marginals'] == observe(asia, [('smoke',0)])['marginals']
        check.assertAlmostEqual(cases['missing']['marginals']['lung'][0], .1)
        assert cases['contradiction']['status'] == 'contradictory-evidence'
        assert cases['impossible']['status'] == 'impossible-evidence'
        assert cases['impossible']['marginals'] is None
    print('PASS missing, contradictory and impossible BIF evidence')
