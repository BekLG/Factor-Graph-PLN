"""Acquire exact public snapshots. No imports or inference on these data."""
import html
import json
import re
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
LOCK = ROOT/'benchmarks'/'sources.json'


def registry():
    records = json.loads(LOCK.read_text())['sources']
    if len({r['file'] for r in records}) != len(records):
        raise ValueError('duplicate catalog file')
    for row in records:
        if (Path(row['file']).name != row['file'] or row['file'] in ('','.','..')
                or not row['url'].startswith('https://')
                or not re.fullmatch('[a-f0-9]{64}',row['sha256'])):
            raise ValueError('invalid source entry')
    return records


def digest(path):
    h = sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def fixture(page):
    marker = 'An example of friends and smokers with cycles:'
    if page.count(marker) != 1:
        raise ValueError('missing or ambiguous Friends and Smokers program')
    match = re.search(r'<div class="problog-editor"[^>]*>(.*?)</div>',
                      page.split(marker)[1], re.S)
    if not match or 'query(smokes(_)).' not in match[1]:
        raise ValueError('unexpected program')
    return html.unescape(match[1]).encode()


def download(url, path):
    subprocess.run(['curl','--proto','=https','-fsSL','--retry','2','--max-time',
                    '180','--output',str(path),url],check=True)


def acquire(row, cache, fetch=download):
    cache.mkdir(exist_ok=True,parents=True)
    target = cache/row['file']

    def verify(path):
        if digest(path) != row['sha256']:
            raise ValueError(f'{target}: SHA-256 mismatch, check the source before replacing')
        if 'program_sha256' in row:
            if sha256(fixture(path.read_text(encoding='utf8'))).hexdigest() != row['program_sha256']:
                raise ValueError('unexpected program hash')

    if target.exists():
        verify(target)
    else:
        if fetch is None:
            raise FileNotFoundError(target)
        with TemporaryDirectory(dir=cache) as tmp:
            partial = Path(tmp)/'partial'
            fetch(row['url'],partial)
            verify(partial)
            partial.replace(target)
    return target
