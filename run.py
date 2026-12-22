#!/usr/bin/env python3
"""Offline launcher. All inference and baseline evaluations run in PeTTa."""
import argparse, hashlib, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLN = ROOT/'vendor/PLN'
NATIVE = (PLN/'lib_pln.metta').read_text()
MODULES = ('temporal', 'bp', 'elimination', 'tree', 'planning', 'junction', 'hybrid',
           'regions', 'importance', 'gibbs', 'proof', 'grounding', 'scenarios', 'deduction', 'ledger', 'replay', 'schedule', 'learning', 'proof_law', 'policy', 'profiling', 'indexed', 'sparse', 'residual', 'stv')
EXT = '\n'.join((ROOT / 'src' / (name + '.metta')).read_text() for name in MODULES)
DEMO = (ROOT/'examples/fetch.metta').read_text()
PIN = '8aaed955dd1e840f04e7c3ac2d7ff8b9a831654b1fdcc513615d12bbd76c572e'
def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def execute(home, rel):
    p = subprocess.run(['sh','run.sh',str(rel),'-s'], cwd=home, text=True,
                       env=dict(os.environ, PYTHONPATH=str(ROOT) + os.pathsep + os.environ.get("PYTHONPATH", "")),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    require(not p.returncode and 'ERROR:' not in p.stdout and '❌' not in p.stdout,
            f'{rel} failed\n{p.stdout[-1800:]}')
    return p.stdout

def evaluate(home, name, program):
    file = home/(name+'.metta')
    file.write_text(program+'\n')
    return execute(home,file.name)

def upstream(home,compat):
    files = sorted((home/'repos/PLN').glob('*/*.metta'))
    require(len(files)==16,'unexpected upstream inventory')
    def check(file):
        rel = file.relative_to(home)
        # Keep the original imports, including RavenInduction's PeTTa library.
        lines = file.read_text().splitlines()
        cut = max(i for i,x in enumerate(lines) if x.startswith('!(import!'))+1
        def extended():
            return evaluate(home,'with_'+file.stem,'\n'.join(lines[:cut]+[EXT]+lines[cut:]))
        adapted=False
        try:
            plain=execute(home,rel)
        except RuntimeError as err:
            signature='Unknown procedure: father/3'
            if not compat or file.name!='Direct.metta' or signature not in str(err):
                raise
            try:
                extended()
            except RuntimeError as other:
                require(signature in str(other),'different extension failure')
            else:
                raise RuntimeError('baseline and extension failed differently')
            # Only these declarations change. No changes to code or expected values.
            adapted=True
            lines=[x.replace('(: => (-> Expression Expression Atom Atom))',
                             '(: => (-> Atom Atom Atom %Undefined%))')
                   .replace('(: ? (-> Expression Atom))','(: ? (-> Atom %Undefined%))')
                   for x in lines]
            plain=evaluate(home,'compat_Direct','\n'.join(lines))
        both=extended()
        def answers(s):
            return [x.strip() for x in s.splitlines() if '✅' in x and 'should' in x]
        result = answers(plain)
        require(result and result==answers(both), f'{file.name}: upstream assertion mismatch')
        return file.name,len(result),adapted
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(check,files))
    for name,n,adapted in results:
        if adapted:
            print('KNOWN baseline issue: Direct.metta father/3 failed in both runs. Retest with two type declarations adapted.')
        print(f'PASS upstream {name}: {n} matching assertion(s)')
    count=sum(n for _,n,_ in results)
    require(count==21,'upstream assertions missing')
    print(f'PASS {len(files)} upstream files, {count} assertions per configuration')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['demo','test','upstream','check','run','benchmark','profile','batch','scale','score','ablate','stv','inbox','conceptnet','budgets','ranking','paths','changes','logic','logic-replay','uncertainty'])
    parser.add_argument('file',nargs='?',type=Path)
    parser.add_argument('--petta',type=Path,default=ROOT/'vendor/PeTTa')
    parser.add_argument('--compat-direct',action='store_true',
                        help='allow two Direct.metta signature fixes only on matching father/3 errors')
    parser.add_argument('--rev',help='inbox: git revision of the old src/bp.metta (default d464aa8)')
    parser.add_argument('--dataset', type=Path, help='Pinned ConceptNet input for benchmark modes')
    args=parser.parse_args()
    if args.mode in ('conceptnet','budgets','ranking','paths','changes') and not args.dataset:
        parser.error(f'{args.mode} requires --dataset')
    if args.mode == 'changes':
        sys.path.insert(0,str(ROOT/'tests'))
        from evaluation.changes import changes
        changes(args.dataset,args.file or ROOT/'results'/'budgets')
        return
    if args.mode == 'ablate':
        sys.path.insert(0,str(ROOT/'tests'))
        from evaluation.ablation import report
        report(args.file or ROOT/'results'/'scale')
        return
    require(shutil.which('swipl'),'Install SWI-Prolog with Janus and PCRE first.')
    require(hashlib.sha256((PLN/'lib_pln.metta').read_bytes()).hexdigest()==PIN,'PLN source differs from pin')
    print('PeTTa:',args.petta.name,'| PLN SHA256:',PIN)
    print(subprocess.check_output(['swipl','--version'],text=True).strip(),flush=True)
    with tempfile.TemporaryDirectory(prefix='tpln-') as d:
        home=Path(d)
        for folder in ('src','lib'):
            shutil.copytree(args.petta/folder,home/folder)
        shutil.copy2(args.petta/'run.sh',home/'run.sh')
        shutil.copytree(PLN,home/'repos/PLN')
        if args.mode in ('upstream','test'):
            upstream(home,args.compat_direct)
        if args.mode in ('check','test','benchmark','profile','batch','scale','score','stv','inbox','conceptnet','budgets','ranking','paths','logic','logic-replay','uncertainty'):
            sys.path.insert(0,str(ROOT/'tests'))
            if args.mode == 'benchmark':
                import benchmark as checks
            else:
                import checks
            def probe(name, source, extended):
                return evaluate(home, name, NATIVE+'\n'+(EXT if extended else '')+'\n'+source)
            if args.mode == 'uncertainty':
                from evaluation.propagate import collect
                collect(probe, args.file or ROOT/'benchmarks')
                return
            if args.mode == 'logic-replay':
                from evaluation.logic_replay import collect
                collect(probe, args.file or ROOT/'benchmarks', home, PIN, EXT)
                return
            if args.mode == 'logic':
                from evaluation.logic_pairs import collect
                collect(probe, args.file or ROOT/'benchmarks')
                return
            if args.mode in ('conceptnet','budgets','ranking','paths'):
                if args.mode == 'paths':
                    from evaluation.paths import study
                    study(probe, args.dataset, args.file or ROOT/'results'/'budgets')
                    return
                if args.mode == 'ranking':
                    from evaluation.ranking import evaluate as rank_queries
                    rank_queries(probe, args.dataset, args.file or ROOT/'results'/'budgets')
                    return
                if args.mode == 'budgets':
                    from evaluation.budgets import sweep
                    sweep(probe, args.dataset, args.file or ROOT/'results'/'budgets')
                    return
                from evaluation.conceptnet import collect
                collect(probe, args.dataset, args.file or ROOT/'results'/'conceptnet')
                return
            if args.mode == 'score':
                from evaluation.forecast import simulate
                simulate(probe, args.file or ROOT/'results'/'scale')
                return
            if args.mode == 'inbox':
                from evaluation.inbox import compare
                compare(probe, args.file or ROOT/'results'/'inbox', args.rev)
                return
            if args.mode == 'scale':
                from evaluation.metrics import collect
                collect(probe, args.file or ROOT/'results'/'scale')
                return
            if args.mode == 'stv':
                from evaluation.stv import collect
                collect(probe, args.file or ROOT/'results'/'stv')
                return
            if args.mode == 'batch':
                import scale_sparse
                scale_sparse.benchmark(probe)
                return
            if args.mode == 'profile':
                import scale_profiling
                scale_profiling.report(probe)
                return
            checks.run(probe)
            if args.mode != 'benchmark':
                import solver_checks
                solver_checks.run(probe)
        if args.mode in ('run','demo'):
            if args.mode=='run' and not args.file:
                parser.error('run requires a MeTTa file')
            src=DEMO if args.mode=='demo' else args.file.read_text()
            print(evaluate(home,'user_program',NATIVE+'\n'+EXT+'\n'+src),end='')
if __name__=='__main__':
    main()
