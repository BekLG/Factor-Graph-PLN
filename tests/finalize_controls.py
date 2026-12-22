"""Small finalization studies against the preserved ConceptNet runs."""
import argparse
import fcntl
import json
from pathlib import Path
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluation.controls import study
from evaluation.finalization import native,audit_run


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices='status pilot native memory analysis tests seal verify resume'.split())
    p.add_argument('root',type=Path)
    args = p.parse_args()
    root = args.root.resolve()
    dest = root/'finalization'
    for directory in ('analysis','figures','logs','results','verification','bp_fixtures'):
        (dest/directory).mkdir(exist_ok=True,parents=True)
    if args.phase=='status':
        print((dest/'status.json').read_text())
        return
    with (dest/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(root,dest,args.phase)


def run(root,dest,phase):
    sealed = (dest/'artifacts.sha256').exists()
    if sealed and phase!='verify':
        raise ValueError('sealed finalization, use verify')
    cfg = dict(pins=study.signature(root),budget=native.BUDGET,grid=list(native.design()),
               prior={p:study.digest((root/p).read_bytes()) for p in
                      ('matrix.json','followup/matrix.json','artifacts.sha256','followup/artifacts.sha256')})
    if cfg['pins']!=json.loads((root/'matrix.json').read_text())['pins']:
        raise ValueError('provenance mismatch')
    manifest = dest/'manifest.json'
    if not manifest.exists():
        study.atomic(manifest,study.encode(dict(run=f'final-{time.time_ns()}',started=time.time(),config=cfg)))
    if json.loads(manifest.read_text())['config']!=json.loads(study.encode(cfg)):
        raise ValueError('changed configuration')
    def state(status,step):
        study.atomic(dest/'status.json',study.encode(dict(status=status,phase=step,time=time.time(),
                    checkpoints=len(list((dest/'results').glob('*.gz'))))))
    actions = {'pilot':lambda:native.run_grid(root,True),'native':lambda:native.run_grid(root),
               'memory':lambda:native.memory(root),'analysis':lambda:audit_run.derive(root),
               'tests':lambda:audit_run.suites(dest),'seal':lambda:audit_run.audit(root,True),
               'verify':lambda:audit_run.audit(root)}
    steps = list(actions)[:-1] if phase=='resume' else [phase]
    for step in steps:
        state('RUNNING',step)
        try:
            actions[step]()
        except BaseException as error:
            state('INTERRUPTED' if isinstance(error,KeyboardInterrupt) else 'FAILED',step)
            raise
        state('COMPLETED_WITH_LIMITATIONS' if step in ('seal','verify') else 'AWAITING_AUDIT',step)


if __name__=='__main__':
    main()
