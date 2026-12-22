"""Run and verify the paired follow-up from a sealed ConceptNet study."""
import argparse
import fcntl
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluation.controls import cost, finish, probes, review, sensitivity
from evaluation.controls.search import Experiment


def status(dest):
    state = json.loads((dest/'status.json').read_text())
    with (dest.parent/'followup.lock').open('a') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            state['state'] = 'RUNNING'
        else:
            if state['state']=='RUNNING':
                state['state'] = 'INTERRUPTED'
    state['checkpoints'] = len(list((dest/'results').glob('*.json')))
    print(json.dumps(state,indent=2))


def execute(exp,cmd):
    root = exp.root
    dest = exp.dest
    if cmd=='verify':
        review.finalize(exp,verify=True)
        return
    if (dest/'artifacts.sha256').exists():
        raise FileExistsError('sealed follow-up, use verify')
    if cmd in ('pilot','resume') and not (dest/'results/pilot_Roman_0000.gz').exists():
        exp.search(True)
        exp.timing(True)
    if cmd in ('resume','search'):
        exp.search()
    if cmd in ('resume','timing'):
        exp.timing()
        cost.Expanded(root).run_expanded()
        cost.confirm(exp)
    if cmd in ('resume','analysis'):
        cost.summarize(exp)
        sensitivity.sensitivity(root)
        sensitivity.accounting(root)
    if cmd in ('resume','confidence'):
        probes.confidence(exp)
    if cmd in ('resume','probes'):
        probes.controls(exp)
        probes.convergence(exp)
        probes.exact_support(exp)
        probes.residual_audit(exp)
    if cmd in ('resume','figures'):
        from evaluation.controls.figures import figures
        figures(root)
    if cmd in ('resume','archive'):
        review.original(root)
    if cmd in ('resume','tests'):
        finish.tests(dest)
    if cmd in ('resume','final'):
        review.finalize(exp)
    else:
        exp.status(cmd,'AWAITING_AUDIT')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['pilot','resume','status','search','timing','analysis',
                                      'probes','confidence','figures','archive','tests','final','verify'])
    p.add_argument('root',type=Path)
    a = p.parse_args()
    root = a.root.resolve()
    dest = root/'followup'
    if a.command=='status':
        status(dest)
        return
    with (root/'followup.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        exp = Experiment(root)
        if a.command=='verify' or (dest/'artifacts.sha256').exists():
            execute(exp,a.command)
            return
        exp.status(a.command)
        try:
            execute(exp,a.command)
        except BaseException as exc:
            exp.status(str(exc),'INTERRUPTED' if isinstance(exc,KeyboardInterrupt) else 'FAILED')
            raise


if __name__=='__main__':
    main()
