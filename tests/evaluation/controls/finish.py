"""Post-run audit, independent measurements and local terminal notification."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import fcntl
import json
import os
import subprocess
import sys
import threading
import time

import run
from . import assurance, analysis, diagnostics, reference_run, report, study


@contextmanager
def phase(root,name):
    path = root/'status.json'
    status = json.loads(path.read_text())
    status.update(phase=name,state='RUNNING',active=[],eta_minutes=None)
    stop = threading.Event()
    def write():
        status.update(heartbeat=time.time(),elapsed_s=time.time()-status['start'])
        study.atomic(path,json.dumps(status,indent=2)+'\n')
        study.atomic(root/'status.md',f"# {status['state']} · {name}\n\n"+json.dumps(status,indent=2)+'\n')
    def beat():
        while not stop.wait(15):
            write()
    study.event(root,phase=name,started=True)
    print(name,flush=True)
    write()
    t = threading.Thread(target=beat,daemon=True)
    t.start()
    try:
        yield status
    except BaseException as exc:
        status.update(state='INTERRUPTED' if isinstance(exc, (KeyboardInterrupt,SystemExit)) else 'FAILED',last_error=str(exc))
        study.event(root,phase=name,failed=str(exc))
        raise
    else:
        study.event(root,phase=name,finished=True)
    finally:
        stop.set()
        t.join()
        write()


def artifacts(root):
    with (root/'artifacts.sha256.tmp').open('w') as out:
        for group in ['analysis','plan','inputs','reproduction','extensions','pilot',
                      'checkpoints','manifest.json','environment.json','matrix.json',
                      'report.md','pr_draft.md']:
            folder = root/group
            for path in sorted(folder.rglob('*')) if folder.is_dir() else [folder]:
                if path.is_file():
                    print(study.digest(path.read_bytes()),' '+str(path.relative_to(root)),file=out)
    (root/'artifacts.sha256.tmp').replace(root/'artifacts.sha256')


def tests(root, verify=False):
    for name,cmd in [('check',['run.py','check']),('upstream',['run.py','upstream']),
                     ('controls',['-m','unittest','test_conceptnet_controls','test_conceptnet_audit'])]:
        log = root/'logs'/('final-'+name+'.log')
        if verify:
            assurance.require(root,name,cmd,[log])
            continue
        with assurance.stage(root,name,cmd,[log]), log.open('w') as f:
            subprocess.run([sys.executable,'-B',*cmd],cwd=run.ROOT,stdout=f,stderr=subprocess.STDOUT,
                           env=dict(os.environ,PYTHONPATH=os.pathsep.join(
                               [str(run.ROOT),str(run.ROOT/'tests')])),check=True)
    subprocess.run(['git','diff','--exit-code','HEAD','--','results','vendor','src'],cwd=run.ROOT,check=True)
    subprocess.run(['git','diff','--check'],cwd=run.ROOT,check=True)


OUTPUTS = {
    'verify':['analysis/reference.json','analysis/reference_timing.csv'],
    'timing':['analysis/search.gz','analysis/inheritance.json'],
    'edits':['analysis/withdrawal.json','analysis/residual-S0-0.gz'],
    'analysis':['analysis/'+name+'.csv' for name in
                ('cells','candidates','paths','thresholds','strata','ranking','paired','edits')],
    'report':['report.md','analysis/updates.csv','analysis/repeats.csv','analysis/resources.csv'],
}


def step(root, name, verify=False):
    paths = [root/p for p in OUTPUTS[name]]
    return (assurance.require if verify else assurance.stage)(root,name,['finish',name],paths)


def complete(root, workers, stages):
    lock = (root/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if (root/'artifacts.sha256').exists():
        raise FileExistsError('sealed run, use verify')
    if 'verify' in stages:
        with phase(root,'verification'), step(root,'verify'):
            if study.check(root):
                raise ValueError('resume missing or invalid shards')
            reference_run.audit(root)
    if 'timing' in stages:
        with phase(root,'isolated timing and search'), step(root,'timing'):
            diagnostics.search(root)
            diagnostics.paired(root)
            (root/'analysis/inheritance.json').write_text(json.dumps(diagnostics.inheritance(),indent=2))
    if 'edits' in stages:
        with phase(root,'live updates'):
            with ThreadPoolExecutor(workers) as pool:
                list(pool.map(lambda i:diagnostics.updates(root,i,workers),range(workers)))
        with phase(root,'cached residual controls'), step(root,'edits'):
            diagnostics.residual(root)
    if 'analysis' in stages:
        with phase(root,'analysis'), step(root,'analysis'):
            analysis.analyze(root)
    if 'tests' in stages:
        with phase(root,'regressions'):
            tests(root)
    if 'report' in stages:
        with phase(root,'report'), step(root,'report'):
            analysis.timing(root)
            analysis.resources(root)
            analysis.update_summary(root)
            report.build(root)
    if 'final' in stages:
        with phase(root,'final audit') as status:
            if (status['remaining'] or study.check(root,replay=False) or
                    not (root/'report.md').is_file()):
                raise ValueError('incomplete run')
            for name in OUTPUTS:
                step(root,name,verify=True)
            tests(root,verify=True)
            numerical(root)
            if study.check(root):
                raise ValueError('invalid shard')
            artifacts(root)
            assurance.ledger(root)
            status['state'] = 'COMPLETED_WITH_LIMITATIONS'
            status['notification'] = study.notify(root,'Benchmark verified',str(root/'report.md'))
    else:
        with phase(root,'awaiting audit') as status:
            status['state'] = 'AWAITING_AUDIT'
    lock.close()


STEPS = ['verify','timing','edits','analysis','tests','report','final']


def numerical(root):
    ref = json.loads((root/'analysis/reference.json').read_text())
    if (ref['maximum_nonwrite_delta']>1e-8 or any(
            not d['field'].endswith('_writes') or d.get('crossing')
            for d in ref['differences'])):
        raise ValueError('reference disagreement')
    if len(report.load(root/'analysis/cells.csv'))!=len(json.loads((root/'matrix.json').read_text())['cells']):
        raise ValueError('missing cells')
    for table in ('repeats','ranking','updates','paired','thresholds','strata','paths'):
        report.load(root/f'analysis/{table}.csv')
    if (root/'analysis/independent.csv').exists():
        for r in report.load(root/'analysis/independent.csv'):
            if int(r['threshold_crossings']) or float(r['max_abs'])>1e-8:
                raise ValueError('independent mismatch')


def verify(root, mode):
    if mode in ('provenance','all'):
        if study.signature(root)!=json.loads((root/'matrix.json').read_text())['pins']:
            raise ValueError('configuration mismatch')
    if mode in ('shards','all') and study.check(root):
        raise ValueError('invalid shards')
    if mode in ('artifacts','all'):
        print('verified files',len(assurance.ledger(root)))
        if (root/'supplementary.sha256').exists():
            print('supplementary',len(assurance.ledger(root,'supplementary.sha256')))
    if mode in ('numerical','all'):
        numerical(root)
    if mode in ('receipts','all'):
        for name in OUTPUTS:
            step(root,name,verify=True)
        tests(root,verify=True)
