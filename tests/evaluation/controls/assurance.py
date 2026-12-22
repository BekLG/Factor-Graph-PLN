"""Immutable checksums and run-bound receipts for commands and batch recovery."""
from contextlib import contextmanager
import json
import time

from .design import digest, dump, read_rows
from .study import atomic, encode, valid


def balance(planned, physical, reused, missed):
    if min(physical,reused,missed)<0 or planned!=physical+reused+missed:
        raise ValueError('unaccounted evaluations')


def hashes(root, paths):
    return {str(p.relative_to(root)):digest(p.read_bytes()) for p in sorted(paths)}


def seal(root, paths):
    data = hashes(root,paths)
    if not data or 'artifacts.sha256' in data:
        raise ValueError('invalid inventory')
    atomic(root/'artifacts.sha256',''.join(f'{v}  {k}\n' for k,v in data.items()))


def ledger(root, name='artifacts.sha256'):
    seen = set()
    for line in (root/name).read_text().splitlines():
        expected, path = line.split('  ',1)
        p = root/path
        if (path in seen or not p.resolve().is_relative_to(root.resolve())
                or digest(p.read_bytes())!=expected):
            raise ValueError('artifact '+path)
        seen.add(path)
    if not seen:
        raise ValueError('empty ledger')
    return seen


def identity(root, name, cmd):
    config = root/'matrix.json'
    meta = root/'manifest.json'
    inputs = hashes(root,[config,meta])
    if name in ('controls','check','upstream','validation'):
        from .study import HERE
        for p in [*HERE.glob('*.py'),*HERE.parents[1].glob('*conceptnet*.py')]:
            inputs['code/'+p.name] = digest(p.read_bytes())
    return dict(stage=name,command=list(map(str,cmd)),run=json.loads(meta.read_text())['run'],
                config=digest(config.read_bytes()),inputs=inputs,
                engines=json.loads(config.read_text())['pins'])


@contextmanager
def stage(root, name, cmd, outputs):
    path = root/'verification'/(name+'.json')
    path.parent.mkdir(exist_ok=True)
    info = dict(identity(root,name,cmd),start=time.time(),status='RUNNING',exit_code=None)
    atomic(path,encode(info))
    try:
        yield
        info.update(outputs=hashes(root,outputs),status='COMPLETED',exit_code=0)
    except BaseException as exc:
        state = 'INTERRUPTED' if isinstance(exc,(KeyboardInterrupt,SystemExit)) else 'FAILED'
        info.update(status=state,exit_code=getattr(exc,'returncode',1))
        raise
    finally:
        info.update(end=time.time())
        atomic(path,encode(info))


def require(root, name, cmd, outputs):
    try:
        info = json.loads((root/'verification'/(name+'.json')).read_text())
        expected = dict(identity(root,name,cmd),status='COMPLETED',exit_code=0,
                        outputs=hashes(root,outputs))
        if info['start']<=info['end'] and all(info[k]==v for k,v in expected.items()):
            return
    except (KeyError,OSError):
        pass
    raise ValueError('missing, stale or unsuccessful receipt '+name)


def cached(path, fp, ids, compute=None):
    """One atomic gzip payload plus a commit marker. Never trust a partial pair."""
    if valid(path,fp,len(ids)):
        rows = list(read_rows(path))
        if [r['id'] for r in rows]==ids and all(r.get('status') for r in rows):
            return rows
    if compute is None:
        raise ValueError('missing or invalid '+str(path))
    rows = compute()
    if [r['id'] for r in rows]!=ids or not all(r.get('status') for r in rows):
        raise ValueError('wrong batch')
    tmp = path.with_suffix('.part')
    dump(tmp,rows)
    tmp.replace(path)
    atomic(path.with_suffix('.json'),encode(dict(id=path.stem,n=len(ids),fingerprint=fp,
                                                 sha=digest(path.read_bytes()))))
    return rows


def publish(check, notify):
    check()
    return notify()
