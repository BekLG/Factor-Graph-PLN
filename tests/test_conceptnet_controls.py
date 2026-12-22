"""Independent fixtures for the optional ConceptNet extension. Run with unittest."""
import unittest


class Selection(unittest.TestCase):
    def test_export_is_not_an_assigned_link(self):
        from evaluation.controls.design import selected
        export = [(1,'IsA','car','red',.9),(2,'IsA','red','color',.9)]
        self.assertTrue(selected('car','color',export))
        self.assertFalse(selected('car','color',export[1:]))
        self.assertFalse(selected('car','color',[(1,'isa','car','red',.9),export[1]]))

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
