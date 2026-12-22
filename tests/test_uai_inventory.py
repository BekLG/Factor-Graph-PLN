"""Ensure preparation cannot score final instances, even with a bad split tag."""
import json
from unittest import TestCase
from unittest.mock import Mock

from evaluation.catalog import ROOT


def run():
    from evaluation.uai_inventory import inspect
    from evaluation.uai_io import Request
    from unittest.mock import patch
    row = dict(task='PR', file='Final-PR.zip', member='PR/x.uai',
               id='Final-PR.zip/PR/x.uai', split='held-out', status='include')
    archive = Mock()
    archive.read.side_effect = [b'MARKOV 1 2 1 1 0 2 1 2', b'0']
    with patch('evaluation.uai_inventory.tuning_check', side_effect=AssertionError):
        reserved = inspect(row, archive)
        assert reserved['status'] == 'reserved' and 'ln_z' not in reserved
        with TestCase().assertRaises(ValueError):
            inspect(dict(row, split='development'), archive)
        with patch.object(Request, 'load', side_effect=ValueError('invalid evidence')):
            bad = inspect(row, archive)
            assert bad['status'] == 'unsupported' and 'invalid evidence' in bad['reason']
            dup = inspect(dict(row, status='duplicate', source='original'), archive)
            assert dup['status'] == 'duplicate' and 'original' in dup['reason']
    data = json.loads((ROOT/'benchmarks/uai.json').read_text())
    rows = data['rows']
    manifest = json.loads((ROOT/'benchmarks/splits.json').read_text())['models']
    assert {r['id'] for r in rows} == {r['id'] for r in manifest if r['task'] in ('MAR','PR')}
    assert len(rows) == 526
    assert sum(r['status']=='reserved' for r in rows) == 285
    for r in rows:
        if r['status'] != 'checked':
            assert r['reason']
        if r['split'] == 'held-out':
            assert r['status']=='reserved' and 'ln_z' not in r
    print('PASS UAI final isolation, duplicate, unsupported and missing reference accounting')
