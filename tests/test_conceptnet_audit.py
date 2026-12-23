"""Recovery and publication gates on isolated, disposable records."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from evaluation.controls import assurance as audit, report


class Recovery(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        for name, data in [('manifest.json', {'run':'A'}), ('matrix.json', {'pins':{'host':'abc'}})]:
            (self.root/name).write_text(json.dumps(data))
        self.log = self.root/'test.log'
        self.log.write_text('exists')
        self.call = lambda: audit.stage(self.root, 'tests', ['true'], [self.log])
        self.check = lambda: audit.require(self.root, 'tests', ['true'], [self.log])

    def test_failed_log_and_interruption(self):
        for error in (SystemExit, KeyboardInterrupt, RuntimeError):
            with self.assertRaises(error), self.call():
                raise error()
            with self.assertRaises(ValueError):
                self.check()

    def test_stale_receipt_or_changed_artifact(self):
        with self.call():
            pass
        self.check()
        for name in ('matrix.json','manifest.json','test.log'):
            p = self.root/name
            old = p.read_bytes()
            p.write_text('{}')
            with self.assertRaises(ValueError):
                self.check()
            p.write_bytes(old)

    def test_shards_and_resume(self):
        f = self.root/'shard.gz'
        compute = Mock(return_value=[dict(id='a',status='answer')])
        for _ in range(2):
            audit.cached(f, 'fp', ['a'], compute)
        compute.assert_called_once()
        for change in ('digest','corrupt','missing'):
            if change=='missing':
                f.unlink()
            if change=='corrupt':
                f.write_bytes(b'bad')
            with self.assertRaises(ValueError):
                audit.cached(f, 'wrong' if change=='digest' else 'fp', ['a'])
            audit.cached(f,'fp',['a'],compute)
        self.assertEqual(compute.call_count,3)

    def test_unverified_cannot_notify(self):
        notify = Mock()
        with self.assertRaises(ValueError):
            audit.publish(self.check,notify)
        notify.assert_not_called()

    def test_ledger(self):
        audit.seal(self.root,[self.log])
        audit.ledger(self.root)
        self.log.write_text('tampered')
        with self.assertRaises(ValueError):
            audit.ledger(self.root)

    def test_accounting(self):
        audit.balance(10,6,3,1)
        with self.assertRaises(ValueError):
            audit.balance(10,6,3,0)

    def test_measurements(self):
        row = dict(arm='PLN',rep='R1',n='10',hit='4',answered='7',invoked='9')
        self.assertIn('40.00%',report.line(row))
        row['hit']='9'
        self.assertIn('90.00%',report.line(row))
        row.update(rep='R2')
        self.assertIn('unsupported',report.line(row))
        with self.assertRaises(FileNotFoundError):
            report.build(self.root)


class Semantics(unittest.TestCase):
    def test_marginals(self):
        from evaluation.controls.probes import inheritance
        data = inheritance()
        self.assertAlmostEqual(data[0]['score'],.8*.7+.2*(.5-.4*.7)/.6)
        self.assertAlmostEqual(data[0]['confidence'],.8*.7*.9*.85)
        self.assertEqual(data[0]['stamps'],[1,2])
        self.assertIsNone(data[-1]['score'])

    def test_witness(self):
        from evaluation.controls.search import witness
        links = [[4,'a','b'],[8,'b','a'],[3,'b','c']]
        self.assertEqual(witness('a','c',links),[links[0],links[2]])
        self.assertFalse(witness('c','a',links))
