"""Measurement contracts for expanded native PLN."""
import unittest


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
