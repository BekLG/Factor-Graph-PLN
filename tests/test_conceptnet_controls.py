"""Independent fixtures for the optional ConceptNet extension. Run with unittest."""
import os
import unittest
from concurrent.futures import ThreadPoolExecutor

from evaluation.controls.engines import Worker, prepare, validate
from evaluation.controls.design import schedules, assign, admit, audit_predicate

A, B, C = '0', '2_pencil', 'STV'
CHAIN = [[1, A, B, 1., .9091], [2, B, C, 1., .9091]]


def job(links=CHAIN, typed=False, goal=C, **options):
    return prepare(A, goal, links, typed, **options)


class Design(unittest.TestCase):
    def test_spelling(self):
        for rel in ['ISA', 'isa', 'isA', 'is_a', 'Inheritance', 'Implication', 'UsedFor', 'Unknown']:
            with self.assertRaises(ValueError):
                audit_predicate(rel)
        self.assertEqual(audit_predicate('IsA'), 'IsA')
        self.assertFalse(admit(A, C, []))
        self.assertFalse(admit(A, C, CHAIN[1:]))
        self.assertTrue(admit(A, C, CHAIN))
        with self.assertRaises(ValueError):
            job(CHAIN + [[1, A, C, .1, .1]])
        with self.assertRaises(ValueError):
            job([[0, A, B, 1., 1.]])

    def test_sidecars(self):
        import numpy as np
        self.assertEqual(len(schedules()), 43)
        s2, s3 = assign('S2-3'), assign('S3-3')
        self.assertEqual(s2[1][21], s3[1][21])
        self.assertNotEqual(s3[0][21], s3[1][21])
        self.assertEqual(assign('wide-2')[0][21], np.random.default_rng(2).uniform(0, 1, 101296)[21])


class Engines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workers = {}
        for arm in ['PLN', 'Jeffreys', 'Plugin'] + (['Roman'] if os.getenv('ROMAN') else []):
            cls.workers[arm] = Worker(arm)
            cls.addClassCleanup(cls.workers[arm].close)

    def test_arithmetic_and_isolation(self):
        half = [[i, a, b, .5, c] for i, a, b, s, c in CHAIN]
        for arm, w in self.workers.items():
            with self.subTest(arm=arm):
                jobs = [job(), job(half), job(CHAIN[:1]), job(), job(CHAIN[:1], goal=B),
                        job(CHAIN[::-1]), job(CHAIN + [CHAIN[-1]]),
                        job([[5, B, A, 1., .9], CHAIN[1]]), job([[6,A,C,0.,.9]])]
                rows = w.run(jobs)
                self.assertAlmostEqual(rows[0]['score'], .9120747025 if arm == 'Jeffreys' else 1., places=8)
                self.assertAlmostEqual(rows[1]['score'], .26, places=8)
                self.assertIsNone(rows[2]['score'])
                self.assertEqual(rows[0]['raw'], rows[3]['raw'])
                self.assertAlmostEqual(rows[4]['score'], .95455 if arm == 'Jeffreys' else 1., places=8)
                for index in (5, 6):
                    self.assertAlmostEqual(rows[0]['score'], rows[index]['score'], places=8)
                if arm in ('Roman', 'PLN'):
                    self.assertIsNone(rows[7]['score'])
                    self.assertTrue(rows[0]['valid'])
                    self.assertEqual(sorted(rows[0]['stamps']), [0,1,2])
                if arm == 'PLN':
                    self.assertAlmostEqual(rows[0]['confidence'], .9091**2)
                    self.assertAlmostEqual(rows[1]['confidence'], .125*.9091**2)
                if arm in ('Plugin','Jeffreys'):
                    self.assertEqual(rows[0]['scopes'], [['X0'],['X0','X1'],['X1','X2']])
                self.assertLess(rows[8]['score'] or 0, .5)

    def test_diamond_cycle_conflict_and_classes(self):
        diamond = CHAIN + [[3,A,'D',1.,.9],[4,'D',C,1.,.9]]
        shared = diamond + [[5,C,'end',1.,.9]]
        for arm, w in self.workers.items():
            rows = w.run([job(diamond), job(shared, goal='end'), job(CHAIN+[[3,C,A,1.,.9]]),
                          job(CHAIN+[[4,B,C,0.,.9091]]), job(typed=True), job(CHAIN[1:], True)])
            for row in rows[:3]:
                self.assertGreater(row['score'], .5)
            if arm == 'PLN':
                self.assertIsNone(rows[4]['score'])  # No concept marginals
            else:
                self.assertGreater(rows[4]['score'], .5)
            if arm in ('Roman', 'PLN'):
                self.assertIsNone(rows[5]['score'])
            if arm == 'Plugin':
                self.assertAlmostEqual(rows[3]['score'], .5, places=8)

    def test_parallel(self):
        def query(s):
            with Worker('PLN') as w:
                return w.run([job([[99,A,C,s,.5]])])[0]['score']
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(query, [.25, .75])), [.25, .75])

class Provenance(unittest.TestCase):
    def test_two_routes_share_only_condition(self):
        from evaluation.controls.engines import wire
        j = job(CHAIN+[[3,A,'D',.9,.9],[4,'D',C,.9,.9]])
        q = wire('Roman', j, 0)
        proof = ['merge/revision', ['by','e2',['by','e1','e0']], ['by','e4',['by','e3','e0']]]
        row = dict(raw=[[':', proof,q['goal'],['STV',1.,.9]]], metrics=[], loaded=[1]*5)
        self.assertTrue(validate('Roman',j,q,row)['valid'])
        proof[2] = proof[1]
        self.assertFalse(validate('Roman',j,q,row)['disjoint'])

class Selection(unittest.TestCase):
    def test_export_is_not_an_assigned_link(self):
        from evaluation.controls.design import selected
        export = [(1,'IsA','car','red',.9),(2,'IsA','red','color',.9)]
        self.assertTrue(selected('car','color',export))
        self.assertFalse(selected('car','color',export[1:]))
        self.assertFalse(selected('car','color',[(1,'isa','car','red',.9),export[1]]))

class Diagnostics(unittest.TestCase):
    def test_stamped_replay_and_no_double_use(self):
        from evaluation.controls.diagnostics import replay
        self.assertEqual(replay(A,C,CHAIN,[0,1,2]), (1.,.9091**2))
        self.assertIsNone(replay(A,C,CHAIN,[0,1,1,2]))
        self.assertIsNone(replay(A,C,CHAIN,[0,1]))
        self.assertIsNone(replay(A,'other',CHAIN,[0,1,2]))

    def test_changes(self):
        from evaluation.controls.diagnostics import residual_edits
        second = CHAIN[:1]+[[3,B,C,.5,.9091]]
        leaf = CHAIN[:1]+[[4,B,'leaf',.4,.9]]
        out = residual_edits(A,C,[CHAIN[:1],CHAIN,second,CHAIN[:1],leaf,CHAIN[:1]])
        self.assertEqual(len(out),6)
        self.assertAlmostEqual(out[1]['cold'],.9120747025,places=8)
        self.assertAlmostEqual(out[2]['cold'],.95455*.5+.04545*.02,places=8)
        self.assertLess(max(r['error'] for r in out),1e-8)
        self.assertEqual(out[0]['cold'],out[-1]['warm'])

    def test_ranking_denominators(self):
        from evaluation.controls.analysis import judge
        rows=[dict(x='a',kind=k,label=l,score=s) for k,l,s in [
            ('positive',1,.8),('negative',0,None),('hard',0,.8),('unknown',None,1.)]]
        result=judge(rows)
        self.assertEqual((result['tp'],result['fp'],result['tn'],result['abstain']),(1,1,0,1))
        self.assertEqual(result['mrr'],.75)
        self.assertEqual(result['precision'],.5)
        self.assertIsNone(judge([dict(r,score=None) for r in rows])['precision'])

@unittest.skipUnless(os.getenv('ROMAN'), 'set ROMAN to the pinned comparison checkout')
class LiveEdit(unittest.TestCase):
    def test_warm_and_rebuilt(self):
        from evaluation.controls.diagnostics import live, withdrawal
        with Worker('Roman') as worker:
            cases = [job(CHAIN[:1]),job(),job([CHAIN[0],[4,B,C,.5,.9091]]),
                     job(CHAIN[:1]),job(CHAIN[:1]+[[5,B,'leaf',1.,.9]]),job(CHAIN[:1])]
            got = live(worker,[cases])
            self.assertEqual([r['raw'] for r in got],[r['raw'] for r in worker.run(cases)])
            probe = withdrawal(worker)
            self.assertEqual(len(probe),3)
            self.assertEqual(probe['named'][-1]['raw'],[])

class Semantics(unittest.TestCase):
    def test_inheritance_and_guard(self):
        from evaluation.controls.diagnostics import inheritance
        rows = inheritance()
        self.assertEqual(rows['missing'], [])
        self.assertEqual(rows['guard'], 'true')
        self.assertEqual(rows['impossible'], ['stv',1,0])
        self.assertEqual(rows['prior'][0], ['stv',1.,.81])
        self.assertEqual(rows['prior'][1], [1,2])
        self.assertEqual(rows['raw_scope'], [[['Inheritance','X0','X1'],2]])

    def test_property_ambiguity_and_templates(self):
        from evaluation.controls.design import inputs,admit
        records={1:dict(x='car',y='red',kind='HasProperty',rel='IsA',c=.91),
                 2:dict(x='red',y='color',kind='IsA',rel='IsA',c=.91)}
        m=assign('S0')
        for clean in (True,False):
            self.assertEqual(admit('car','color',inputs(dict(ids=[1,2]),records,m,clean)),not clean)
        records[1].update(x='salmon',kind='IsA')
        self.assertTrue(admit('salmon','color',inputs(dict(ids=[1,2]),records,m,True)))
        overlap=inputs(dict(ids=[1,2,2]),records,assign('S3-1'),True)
        self.assertEqual(overlap[1],overlap[2])
        conflict=inputs(dict(ids=[1,2,101297],zeros=[101297]),records,assign('S3-1'),True)
        self.assertEqual(conflict[2][3],0)
        self.assertEqual(conflict[1][4],conflict[2][4])
        self.assertNotEqual(conflict[1][0],conflict[2][0])

class Metrics(unittest.TestCase):
    def test_process_counter_is_not_per_query(self):
        from evaluation.controls.analysis import per_query
        rows=[dict(metrics=dict(expansions=n)) for n in [3,6,10]]
        self.assertEqual([r['expansions'] for r in per_query(rows)],[3,3,4])
        self.assertEqual([r['expansions'] for r in per_query(rows[:1])],[3])
        self.assertEqual(rows[-1]['metrics']['expansions'],10)

class Recovery(unittest.TestCase):
    def test_marker_requires_identity_content_and_count(self):
        import tempfile
        import json
        from pathlib import Path
        from evaluation.controls.study import valid,digest
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'shard.gz'
            path.write_bytes(b'first')
            self.assertIsNone(valid(path,'run',1))
            path.with_suffix('.json').write_text(json.dumps(dict(
                id=path.stem,fingerprint='run',n=1,sha=digest(path.read_bytes()))))
            self.assertIsNotNone(valid(path,'run',1))
            self.assertIsNone(valid(path,'different',1))
            self.assertIsNone(valid(path,'run',2))
            path.write_bytes(b'corrupt')
            self.assertIsNone(valid(path,'run',1))

    def test_notification_fails_locally(self):
        from unittest.mock import patch
        import tempfile
        from pathlib import Path
        from evaluation.controls.study import notify
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'manifest.json').write_text('{"run":"trial"}')
            with patch('subprocess.run',side_effect=FileNotFoundError('notify-send')):
                self.assertFalse(notify(root,'BLOCKED','diagnostics'))
            self.assertIn('BLOCKED',(root/'events.jsonl').read_text())

class Exact(unittest.TestCase):
    def test_compiled_chain_by_enumeration(self):
        from itertools import product
        from evaluation.controls.engines import wire
        for arm in ('Jeffreys','Plugin'):
            with Worker(arm) as worker:
                for s,c in [(.5,.1),(1.,.9091),(.71839274235618,.38246149521349)]:
                    links=[[i,x,y,s,c] for i,x,y,*_ in CHAIN]
                    j=job(links,debug=True)
                    row=worker.run([j])[0]
                    self.assertEqual(wire(arm,j,1)['kb'][1][1][1],['stv',s,c])
                    t=s if arm=='Plugin' else .5+c*(s-.5)
                    self.assertAlmostEqual(row['tables'][1][2][1][1],t,places=14)
                    mass=[0.,0.]
                    for b,y in product((0,1),repeat=2):
                        p=t if b else .02
                        mass[y]+=(t if b else 1-t)*(p if y else 1-p)
                    self.assertAlmostEqual(row['score'],mass[1]/sum(mass),places=8)
