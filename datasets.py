"""Section 11.2 dataset preparation. Run from the repository root."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent/'tests'))
from evaluation.catalog import acquire, download, registry, ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('fetch','verify','split','profile','import','compare','bif','uai','references','logic','uncertainty','occupancy','occupancy-pilot'))
    parser.add_argument('--cache',type=Path,default=ROOT/'.datasets')
    parser.add_argument('--output',type=Path,default=ROOT/'benchmarks')
    parser.add_argument('--split',choices=('development','held-out'))
    args = parser.parse_args()
    if args.action=='occupancy-pilot':
        if args.split=='held-out':
            parser.error('occupancy pilot is development only')
        from evaluation.occupancy_pilot import pilot
        from evaluation.occupancy_scores import report
        report(pilot(args.cache,args.output),args.output)
        return
    if args.action=='occupancy':
        if args.split:
            parser.error('occupancy audits both protocols together without held-out scoring')
        from evaluation.occupancy import prepare
        prepare(args.cache,args.output)
        return
    if args.action=='uncertainty':
        if args.split=='held-out':
            parser.error('uncertainty controls are development only')
        from evaluation.second_order import prepare
        prepare(args.output)
        return
    if args.action=='logic':
        if args.split=='held-out':
            parser.error('logic fixtures are development only')
        from evaluation.friends import prepare
        prepare(args.cache,args.output)
        return
    if args.action=='references':
        if args.split == 'held-out':
            parser.error('reference checks are development only')
        from evaluation.oracle_run import prepare
        prepare(args.cache,args.output)
        return
    if args.action=='uai':
        from evaluation.uai_inventory import prepare
        prepare(args.cache,args.output,args.split)
        return
    if args.action=='bif':
        from evaluation.bif_requests import prepare
        prepare(args.cache,args.output,args.split)
        return
    if args.action=='compare':
        from evaluation.import_check import check
        check(args.cache,args.output)
        return
    if args.action=='import':
        from collections import Counter
        from evaluation.imported import models
        counts=Counter(row['task'] for row,model in models(args.cache,args.split))
        print('Imported',dict(counts))
        return
    for row in registry():
        path = acquire(row,args.cache,download if args.action=='fetch' else None)
        print('verified',path.name,flush=True)
    if args.action in ('split','profile'):
        from evaluation.splits import inventory,write
        manifest=inventory(registry(),args.cache)
        write(args.output,'splits.json',manifest)
        if args.action=='profile':
            from evaluation.structure import profiles
            write(args.output,'profiles.json',profiles(args.cache,manifest))


if __name__=='__main__':
    main()
