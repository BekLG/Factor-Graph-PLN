"""Independent checks of the archive, follow-up payloads and result tables."""
from collections import Counter
import json
import time

from . import assurance, finish, study
from .analysis import write
from .cost import EXPANDED, MODES, NATIVE, stats
from .design import digest, read_rows
from .report import load


def original(root,verify=False):
    dest = root/'followup'
    paths = [dest/'verification/original.json']
    cmd = ['verify','shards','provenance','artifacts','numerical']
    if verify:
        assurance.require(dest,'archive',cmd,paths)
        info = json.loads(paths[0].read_text())
        if info['ledger']!=digest((root/'artifacts.sha256').read_bytes()):
            raise ValueError('changed archive ledger')
        return
    with assurance.stage(dest,'archive',cmd,paths):
        for mode in cmd[1:]:
            finish.verify(root,mode)
        study.atomic(paths[0],study.encode(dict(ledger=digest((root/'artifacts.sha256').read_bytes()),
                                               matrix=digest((root/'matrix.json').read_bytes()))))


def inspect(exp):
    """Require every named grid, even if a whole directory or mode went missing."""
    dest = exp.dest
    totals = Counter()
    outcomes = Counter()
    for path in sorted((dest/'results').glob('*.gz')):
        if path.name=='changes.json.gz':
            continue
        meta = json.loads(path.with_suffix('.json').read_text())
        if not study.valid(path,meta['fingerprint'],meta['n']):
            raise ValueError(path.name)
        rows = list(read_rows(path))
        if len(rows)!=meta['n'] or not all(r.get('id') and r.get('status') for r in rows):
            raise ValueError('malformed '+path.name)
        totals[path.stem.split('_')[0]] += len(rows)
        outcomes.update(r['status'] for r in rows)
    size = len(exp.ids)
    sample = len(exp.sample)
    residual = len(json.loads((dest/'residual.json').read_text()))
    expected = dict(search=size*len(NATIVE),oracle=len(exp.fail),
                    filter=sum(r['class_selected'] for r in exp.cases),
                    expanded=size,confidence=6*4*size,bp=2*4*12,
                    probe=len(NATIVE)*len(exp.sample[::3]),pilot=len(MODES)*len(exp.sample[::3]))
    for i in range(4):
        n = sample if i else size
        expected.update({f'time{i}':len(MODES)*n,f'confirm{i}':5*n,f'expanded{i}':n})
    for i in range(10):
        expected[f'perm{i}'] = 3*(len(exp.fail)+len(exp.match))
    for b in (100,256,512):
        expected[f'belief{b}'] = residual*len(NATIVE)
    if totals!=Counter(expected):
        raise ValueError(('incomplete experiments',totals-Counter(expected),Counter(expected)-totals))
    return totals,outcomes


def verify_tables(exp):
    dest = exp.dest
    a = dest/'analysis'
    for name in ('worlds','rank','rank_pairs','rank_groups','cycles','limits','decisions','curves','filter',
                 'orders','paired','contrasts','beliefs','repeats','timing','confidence','confirm_repeats',
                 'accounting','failures','comparison','proofs','sweeps','steps','inheritance','writes','eligibility'):
        load(a/(name+'.csv'))
    if len(load(a/'failures.csv'))!=len(exp.fail) or len(load(a/'search.csv'))!=len(NATIVE)+1:
        raise ValueError('search coverage')
    for row in load(a/'comparison.csv'):
        mode = row['mode']
        extra = mode==EXPANDED
        key = 'q128-s96-original' if extra else mode
        raw = exp.batches('confirm0',key,exp.ids,beliefs=256 if extra else 100,timed=True)
        source = exp.batches('expanded0' if extra else 'time0',key,exp.ids,
                             beliefs=256 if extra else 100,timed=True)
        if any(r['raw']!=s['raw'] for r,s in zip(raw,source,strict=True)):
            raise ValueError('unpaired comparison')
        if any(row[k]!=('' if v is None else str(v)) for k,v in stats(raw).items()):
            raise ValueError('timing aggregation')
    for r in load(a/'decisions.csv'):
        if (sum(int(r[k]) for k in ('miss','no_result','invalid','nonconvergent','timeout',
                'unsupported','below','accepted'))!=int(r['n']) or
                int(r['below'])+int(r['accepted'])!=int(r['answered'])):
            raise ValueError('decision accounting')
    for r in load(a/'steps.csv')+load(a/'inheritance.csv'):
        if r['expected'] and abs(float(r['expected'])-float(r['score']))>1e-8:
            raise ValueError('rule mismatch')
    if any(r['crossing']!='False' for r in load(a/'writes.csv')):
        raise ValueError('decision drift')
    for r in load(a/'rank.csv'):
        if not 0<=float(r['pessimistic'])<=float(r['delta'])<=float(r['optimistic'])<=1:
            raise ValueError('invalid tie interval')
    if len(list((dest/'figures').glob('*.png')))<11:
        raise ValueError('missing figures')


def inventory(dest):
    return [dest/p for p in ('manifest.json','matrix.json','residual.json')]+[
        p for group in ('results','figures','analysis','verification')
        for p in (dest/group).rglob('*') if p.is_file() and not p.name.endswith('.tmp')]


def finalize(exp,verify=False):
    dest = exp.dest
    original(exp.root,True)
    finish.tests(dest,verify=True)
    finish.verify(exp.root,'provenance')
    finish.verify(exp.root,'artifacts')
    if verify:
        seen = assurance.ledger(dest)
        if seen!={str(p.relative_to(dest)) for p in inventory(dest)}:
            raise ValueError('incomplete ledger')
    totals,outcomes = inspect(exp)
    payload = dest/'analysis/execution.csv'
    command = ['verify','numerical','search','accounting','timing']
    if not verify:
        with assurance.stage(dest,'validation',command,[payload]):
            verify_tables(exp)
            rebuild(exp)
            write(payload,[dict(phase=k,calls=v) for k,v in sorted(totals.items())]+[
                dict(phase=k,calls=len(load(dest/f'analysis/{k}.csv'))) for k in ('steps','inheritance')]+
                [dict(phase='hash_seed_replays',calls=hash_calls(dest)),
                 dict(phase='residual_schedule',calls=sum(r['schedule']=='residual'
                     for r in load(dest/'analysis/sweeps.csv')))])
        assurance.seal(dest,inventory(dest))
    assurance.require(dest,'validation',command,[payload])
    assurance.ledger(dest)
    count = sum(int(r['calls']) for r in load(payload))
    print('verified follow-up',count,totals,outcomes,flush=True)
    if not verify:
        study.atomic(dest/'status.json',study.encode(dict(state='COMPLETED_WITH_LIMITATIONS',
            phase='audit',calls=count,completed=time.time(),outcomes=outcomes,
            elapsed=time.time()-json.loads((dest/'manifest.json').read_text())['started'])))


def rebuild(exp):
    """Regenerate summary tables off to the side, without invoking solvers."""
    from copy import copy
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from . import cost, probes, sensitivity, figures

    with TemporaryDirectory(prefix='cn-review-') as tmp:
        root = Path(tmp)
        for name in ('plan','matrix.json','analysis','status.json','extensions'):
            (root/name).symlink_to(exp.root/name)
        sandbox = copy(exp)
        sandbox.root = root
        sandbox.dest = root/'followup'
        for name in ('analysis','figures'):
            (sandbox.dest/name).mkdir(parents=True)
        for name in ('results','residual.json'):
            (sandbox.dest/name).symlink_to(exp.dest/name)
        cost.summarize(sandbox)
        cost.confirm(sandbox,execute=False)
        sensitivity.sensitivity(root)
        sensitivity.accounting(root)
        probes.confidence(sandbox,execute=False)
        probes.exact_support(sandbox)
        figures.figures(root)
        for path in sandbox.dest.glob('*/*.csv'):
            original = exp.dest/path.relative_to(sandbox.dest)
            if path.read_bytes()!=original.read_bytes():
                raise ValueError('regeneration mismatch '+str(path.name))


def hash_calls(dest):
    import gzip
    count = 0
    for seed in (0,271):
        with gzip.open(dest/f'results/hash{seed}/changes.json.gz','rt') as f:
            rows = json.load(f)
        count += 2*len(rows)+sum(r['operation']=='add' for r in rows)
    return count
