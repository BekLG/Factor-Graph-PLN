from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256


def run(execute):
    from evaluation.catalog import acquire, fixture, registry
    from unittest import TestCase
    check = TestCase()
    assert len(registry()) == 14
    for record in registry():
        assert record['license'] and record['attribution'] and len(record['sha256']) == 64
    with TemporaryDirectory() as tmp:
        source = dict(file='example.zip',url='https://example.org/test',
                      sha256=sha256(b'known').hexdigest())
        dest = Path(tmp)/source['file']
        with check.assertRaises(ValueError):
            acquire(source,Path(tmp),lambda url,p:p.write_bytes(b'bad'))
        assert not dest.exists()
        acquire(source,Path(tmp),lambda url,p:p.write_bytes(b'known'))
        assert acquire(source,Path(tmp),None)==dest
        dest.write_bytes(b'changed')
        with check.assertRaises(ValueError):
            acquire(source,Path(tmp),None)
    with check.assertRaises(ValueError):
        fixture('<div>wrong fixture</div>')
    print('PASS acquisition, pinned cache and fixture checks')
