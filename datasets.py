"""Section 11.2.1 dataset preparation. Run from the repository root."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent/'tests'))
from evaluation.catalog import acquire, download, registry, ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('fetch','verify','split'))
    parser.add_argument('--cache',type=Path,default=ROOT/'.datasets')
    parser.add_argument('--output',type=Path,default=ROOT/'benchmarks')
    args = parser.parse_args()
    for row in registry():
        path = acquire(row,args.cache,download if args.action=='fetch' else None)
        print('verified',path.name,flush=True)
    if args.action=='split':
        from evaluation.splits import inventory,write
        write(args.output,'splits.json',inventory(registry(),args.cache))


if __name__=='__main__':
    main()
