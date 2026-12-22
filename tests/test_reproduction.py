"""Section 11.2.9 development validation."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import json


def run():
    from reproduce import compare, proof_match
    with TemporaryDirectory() as d:
        root = Path(d)
        a,b = root/'a',root/'b'
        a.mkdir()
        b.mkdir()
        for path,ms in ((a,1.),(b,2.)):
            (path/'logic-pairs.json').write_text(json.dumps(
                {'paired':[{'graph':{'query_ms':ms,'strength':.75}}]}))
        assert compare(a,b,'logic-pairs.json')=='timing-only'
        altered = json.loads((b/'logic-pairs.json').read_text())
        altered['paired'][0]['graph']['strength'] = .7500000000001
        (b/'logic-pairs.json').write_text(json.dumps(altered))
        assert compare(a,b,'logic-pairs.json')=='changed'
        altered['paired'][0]['graph']['query_ms'] = -1
        (b/'logic-pairs.json').write_text(json.dumps(altered))
        with TestCase().assertRaises(ValueError):
            compare(a,b,'logic-pairs.json')
        (b/'logic-pairs.json').write_text('{"paired":[]}')
        assert compare(a,b,'logic-pairs.json')=='changed'
        assert compare(a,b,'absent.json')=='missing'
        assert proof_match(dict(petta_sha256='a',steps=[1]),dict(petta_sha256='b',steps=[1]))
        assert not proof_match(dict(steps=[1]),dict(steps=[2]))
    print('PASS fixture drift and proof replay comparison')
