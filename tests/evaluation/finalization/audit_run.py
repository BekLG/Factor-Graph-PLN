"""Independent reconstruction, test receipts and sealing for the last round."""
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

from ..controls import assurance, study
from ..controls.analysis import write
from ..controls.report import load
from . import native, numerical, paired
from .evidence import evidence
from .figures import figures

HERE = Path(__file__).resolve().parent
SUITES = {'extension':['-m','unittest','test_conceptnet_controls','test_conceptnet_audit','test_final_controls'],
          'check':['run.py','check'],'upstream':['run.py','upstream']}


def identity(dest):
    base = HERE.parents[1]
    paths = [*HERE.glob('*.py'),HERE/'bp.pl',base/'finalize_controls.py',base/'test_final_controls.py',
             *base.glob('test_conceptnet*.py'),*HERE.with_name('controls').glob('*.py'),
             HERE.with_name('controls')/'worker.pl',base/'audit.py',base/'evaluation/ranking.py']
    manifest = dest/'manifest.json'
    meta = json.loads(manifest.read_text())
    return dict(run=meta['run'],config=study.digest(manifest.read_bytes()),
                engines=meta['config']['pins'],inputs=assurance.hashes(base,paths))


def suites(dest,verify=False):
    info = identity(dest)
    for name,args in SUITES.items():
        cmd = ['python3',*args]
        log = dest/f'verification/{name}.txt'
        path = log.with_suffix('.json')
        expected = dict(info,stage=name,command=cmd)
        if not verify:
            record = dict(expected,start=time.time(),status='RUNNING',exit_code=None)
            study.atomic(path,study.encode(record))
            with log.open('w') as f:
                result = subprocess.run(cmd,cwd=HERE.parents[2],env=dict(os.environ,PYTHONPATH='.:tests'),
                                        stdout=f,stderr=subprocess.STDOUT)
            record.update(end=time.time(),status='FAILED' if result.returncode else 'COMPLETED',
                          exit_code=result.returncode,outputs=assurance.hashes(dest,[log]))
            study.atomic(path,study.encode(record))
            result.check_returncode()
        r = json.loads(path.read_text())
        expected.update(status='COMPLETED',exit_code=0,outputs=assurance.hashes(dest,[log]))
        if any(r.get(k)!=v for k,v in expected.items()) or r['start']>r['end']:
            raise ValueError('invalid test receipt '+name)
        print(name,log.read_text().splitlines()[-1],flush=True)


def derive(root,verify=False):
    d = root/'finalization'
    models = numerical.historical(root)
    numerical.population(root,models)
    rows = numerical.controls(root,models,verify)
    evidence(root,rows)
    memory = native.memory(root,True)
    write(d/'analysis/memory.csv',memory)
    paired.report(root)
    figures(root)
    records = native.source(root)
    pilot = sum(len(native.execute(root,records,('fixed',s,'cap128',False),pilot=True))
                for s in native.PILOT)
    matrix = load(d/'analysis/native.csv')
    counts = Counter()
    for r in matrix:
        counts.update({k:int(r[k]) for k in ('n','calls','reused','miss')})
    assurance.balance(*[counts[k] for k in ('n','calls','reused','miss')])
    if len(matrix)!=len(list(native.design())) or any(int(r['invalid']) for r in matrix):
        raise ValueError('incomplete matrix or invalid proof')
    calls = dict(native=counts['calls'],pilot=pilot,memory=sum(r['n'] for r in memory),bp=len(rows))
    write(d/'analysis/accounting.csv',[dict(planned_native=counts['n'],miss=counts['miss'],
          reused=counts['reused'],**calls,total_new=sum(calls.values()),
          **Counter(r['solver_status'] for r in rows))])


def inventory(dest):
    return [dest/'manifest.json',*(p for directory in ('results','analysis','figures','bp_fixtures','verification')
            for p in (dest/directory).iterdir() if p.is_file() and p.suffix!='.part')]


def audit(root,seal=False):
    dest = root/'finalization'
    suites(dest,True)
    for directory in (root,root/'followup'):
        assurance.ledger(directory)
    if (root/'supplementary.sha256').exists():
        assurance.ledger(root,'supplementary.sha256')
    if not seal and assurance.ledger(dest)!={str(p.relative_to(dest)) for p in inventory(dest)}:
        raise ValueError('incorrect inventory')
    with TemporaryDirectory() as name:
        temp = Path(name)
        for p in ('plan','analysis','extensions','followup','matrix.json'):
            (temp/p).symlink_to(root/p)
        out = temp/'finalization'
        for p in ('results','analysis','figures','bp_fixtures'):
            (out/p).mkdir(parents=True)
        (out/'manifest.json').symlink_to(dest/'manifest.json')
        for p in (dest/'results').iterdir():
            if p.name not in ('models.json','selected.json'):
                (out/'results'/p.name).symlink_to(p)
        derive(temp,True)
        for p in out.rglob('*'):
            if p.is_file() and not p.is_symlink() and p.read_bytes()!=(dest/p.relative_to(out)).read_bytes():
                raise ValueError('reconstruction mismatch '+p.name)
    if seal:
        assurance.seal(dest,inventory(dest))
    print('verified',len(assurance.ledger(dest)),'files')
