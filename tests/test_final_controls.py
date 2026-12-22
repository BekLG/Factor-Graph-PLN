"""Measurement contracts independent of any particular loopy solver error."""
import copy
import unittest

from evaluation.finalization.reference import compare, exact, summarize


class Numerical(unittest.TestCase):
    def test_distinct_decisions(self):
        for before,after,truth,crossing,error in [
                (.3,.6,.7,True,False),(.7,.6,.4,False,True),
                (.4,.5,.3,True,True),(.5,.6,.5,False,False)]:
            r = compare(before,'Limit',after,'Converged',truth)
            self.assertEqual((r['crossed_baseline_threshold'],r['disagrees_with_exact_decision']),
                             (crossing,error))
            self.assertIsNone(r['baseline_decision'])

    def test_undefined(self):
        r = compare(.7,'Limit',.8,'Converged',None)
        self.assertEqual(r['classification'],'undefined_posterior')
        self.assertFalse(r['decision_valid'])
        self.assertIsNone(r['exact_decision'])
        self.assertIsNone(r['disagrees_with_exact_decision'])

    def test_missing_and_limit(self):
        for score,state in [(None,'NoResult'),(.7,'Limit'),(.8,'Unsupported')]:
            r = compare(.2,'Limit',score,state,.3)
            self.assertIsNone(r['updated_decision'])
            self.assertIsNone(r['disagrees_with_exact_decision'])
        with self.assertRaises(ValueError):
            compare(.3,'Limit',float('nan'),'Converged',.4)

    def test_axis_and_reference(self):
        fs = [['Factor',[['B',2],['A',2]],[[.9,.3],[.1,.7]]],['Factor',[['A',2]],[0,1]]]
        original = copy.deepcopy(fs)
        self.assertAlmostEqual(exact(fs,'B')['exact_probability'],.7)
        self.assertEqual(fs,original)
        for invalid in [[['Factor',[['X',2],['X',2]],[[1,1],[1,1]]]],
                        [['Factor',[['X',2]],[1,-1]]], [['Factor',[['X',2]],[1]]]]:
            with self.assertRaises(ValueError):
                exact(invalid,'X')

    def test_structural_zero_and_underflow(self):
        zero = exact([['Factor',[['X',2]],v] for v in ([1,0],[0,1])],'X')
        self.assertEqual(zero['supported'],0)
        self.assertIsNone(zero['exact_probability'])
        tiny = exact([['Factor',[['X',2]],[1e-200,1e-200]]]*2,'X')
        self.assertEqual(tiny['supported'],2)
        self.assertEqual(tiny['float_z'],0.)
        self.assertEqual(tiny['exact_probability'],.5)

    def test_baseline_alone_undercounts(self):
        rows = [compare(.7,'Limit',.8,'Converged',.4),compare(.4,'Limit',.7,'Converged',.45)]
        self.assertEqual(sum(r['crossed_baseline_threshold'] for r in rows),1)
        self.assertEqual(summarize(rows)['disagreements'],2)
        self.assertAlmostEqual(summarize(rows)['mae'],.325)


class Native(unittest.TestCase):
    def test_paired_jobs(self):
        from evaluation.finalization.native import job
        records = {i:dict(rel='IsA',kind=k,x='A',y='B',c=.8)
                   for i,k in [(1,'IsA'),(2,'HasProperty')]}
        case = dict(x='A',y='B',ids=[2,1])
        a = job(case,records,'S2-0',False)
        b = job(case,records,'S2-0',True)
        self.assertEqual([a[k] for k in ('tasks','steps','beliefs')],[128,96,256])
        self.assertEqual(a['links'][1:],b['links'])
        self.assertNotEqual(b['links'],job(case,records,'S2-1',True)['links'])

    def test_missing_rank(self):
        from evaluation.finalization.native import ranks
        stats = ranks([dict(x='A',label=1,score=None,kind='positive'),
                       dict(x='A',label=0,score=.6,kind='hard')])
        self.assertEqual(stats['mrr'],0)
        self.assertEqual(stats['coverage'],.5)


class Audit(unittest.TestCase):
    def test_cutoff_roundoff(self):
        row = compare(None,'NoResult',.5-1e-13,'Converged',.5)
        self.assertTrue(row['exact_tie'])
        self.assertTrue(row['near_cutoff'])
        self.assertTrue(row['disagrees_with_exact_decision'])

    def test_core(self):
        from evaluation.finalization.evidence import core
        fs = [['Factor',[['X',2]],v] for v in ([1,0],[1,1],[0,1])]
        self.assertEqual(core(fs,'X'),[0,2])

    def test_native_cache_recovery(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from evaluation.controls.assurance import cached, balance, seal, ledger
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            p = d/'result.gz'
            def create():
                return [dict(id='q',status='answer')]
            cached(p,'seed1',['q'],create)
            self.assertEqual(cached(p,'seed1',['q'],self.fail),create())
            with self.assertRaises(ValueError):
                cached(p,'seed2',['q'])
            seal(d,[p])
            p.write_bytes(b'partial')
            with self.assertRaises(ValueError):
                ledger(d)
            self.assertEqual(cached(p,'seed1',['q'],create),create())
        with self.assertRaises(ValueError):
            balance(12,9,2,0)

    def test_real_tree(self):
        from evaluation.finalization.solver import Host, solve
        fs = [['Factor',[['A',2]],[0,1]],['Factor',[['B',2],['A',2]],[[.9,.3],[.1,.7]]]]
        with Host() as host:
            for mode in ('synchronous','residual'):
                out = solve(host,fs,'B',mode)
                self.assertEqual(out['status'],'Converged')
                self.assertAlmostEqual(out['score'],.7,places=8)
                self.assertLess(out['post_residual'],1e-8)
