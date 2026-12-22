"""Command-line entry point for the optional three-engine benchmark."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluation.controls import design, pilot, study, finish, reference_run


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['all','reproduce','finish','plan','pilot','freeze','status','resume','pause','verify'])
    p.add_argument('root',type=Path)
    p.add_argument('--workers',type=int,default=4,choices=[1,2,4])
    p.add_argument('--watch',action='store_true')
    p.add_argument('--stop-after',type=int)
    p.add_argument('--steps',nargs='+',choices=finish.STEPS,default=finish.STEPS)
    p.add_argument('--mode',choices=['shards','artifacts','provenance','numerical','receipts','all'],
                   default='shards')
    a = p.parse_args()
    root = a.root.resolve()
    if a.command in ('all','reproduce'):
        reference_run.reproduce(root)
        if a.command=='all':
            design.plan(root/'inputs',root/'plan')
            pilot.measure(root)
            study.create(root,a.workers)
            if study.resume(root)=='MATRIX_FINISHED':
                finish.complete(root,a.workers,finish.STEPS)
    elif a.command=='finish':
        finish.complete(root,a.workers,a.steps)
    elif a.command=='plan':
        design.plan(root/'inputs',root/'plan')
    elif a.command=='pilot':
        pilot.measure(root)
    elif a.command=='freeze':
        study.create(root,a.workers)
    elif a.command=='resume':
        print(study.resume(root,a.stop_after))
    elif a.command=='status':
        study.status(root,a.watch)
    elif a.command=='pause':
        (root/'pause').touch()
    elif a.command=='verify':
        finish.verify(root,a.mode)


if __name__=='__main__':
    main()
