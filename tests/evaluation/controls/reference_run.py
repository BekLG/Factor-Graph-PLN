"""Reproduce from a detached reference checkout and audit against its archives."""
import csv
import gzip
import json
from collections import defaultdict
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import time

from .design import digest
from .study import event, atomic, encode

PIN = '4fffb8916eba73d44b0090fd5c7b8b57f86997ae'
DATA = {
    'conceptnet_background.metta':'907183e6f4634e0c6483f9bbffe14687c95d250393a392daf2625e3aafa1235c',
    'conceptnet_background.jsonl':'3c539d1b2882e38722b57480c07b06cbea55529b87a68a10cc0dfc6471940f8f',
    'conceptnet_manifest.json':'41a39f19abe98af4675c117452bc1919f72f8feef6a3234be8b53836a07fd0c7',
    'export_conceptnet.py':'90aa0078fb435d4f53cdb1761dc0e2e427c16d57b829521f05cf848554ee5a03',
}


def reproduce(root):
    base = root/'base'
    for name in ['logs','analysis','checkpoints','extensions','reproduction']:
        (root/name).mkdir(exist_ok=True)
    if subprocess.check_output(['git','-C',base,'rev-parse','HEAD'],text=True).strip()!=PIN:
        raise ValueError('reference commit')
    if subprocess.check_output(['git','-C',base,'status','--porcelain','-uno']):
        raise ValueError('modified reference')
    if any(digest((root/'inputs'/k).read_bytes())!=v for k,v in DATA.items()):
        raise ValueError('input lock')
    manifest = root/'manifest.json'
    if not manifest.exists():
        atomic(manifest,encode(dict(run=root.name,started=time(),pins=dict(base=PIN),inputs=DATA)))
    if any((root/'reproduction').iterdir()):
        raise FileExistsError('use a new output root or resume the existing study')
    for mode in ['check','conceptnet','budgets','ranking','paths','changes']:
        cmd = [sys.executable,'-Bu','run.py',mode]
        if mode!='check':
            out = root/'reproduction'/('conceptnet' if mode=='conceptnet' else 'budgets')
            cmd.extend([out,'--dataset',root/'inputs/conceptnet_background.metta'])
        event(root,start=mode)
        with (root/'logs'/(mode+'.log')).open('w') as f:
            result = subprocess.run(cmd,cwd=base,stdout=f,stderr=subprocess.STDOUT)
        event(root,mode=mode,rc=result.returncode)
        result.check_returncode()
    audit(root)


def audit(root):
    """Recursive row audit. Timings and allocation fields have a separate scope."""
    archived = root/'base/results'
    actual = root/'reproduction'
    diff, timings = [],defaultdict(list)
    counts = defaultdict(int)
    max_error = 0.
    def compare(a,b,key,path=''):
        nonlocal max_error
        if isinstance(a,dict) and isinstance(b,dict):
            if a.keys()!=b.keys():
                raise ValueError(('fields',key))
            for k in a:
                compare(a[k],b[k],key,path+'.'+k)
        elif isinstance(a,list) and isinstance(b,list):
            for i,(v,w) in enumerate(zip(a,b,strict=True)):
                compare(v,w,key,path+f'[{i}]')
        elif path.endswith('_ms') and not path.endswith('deadline_ms'):
            timings[key[0],path].append((a,b))
        elif path.endswith(('child_peak_kib','index_bytes')):
            return
        elif type(a) in (int,float) and type(b) in (int,float):
            crosses = (a>=.5)!=(b>=.5)
            writes = path.endswith('_writes')
            if not writes:
                max_error = max(max_error,abs(a-b))
            if abs(a-b)>1e-8 or crosses:
                diff.append(dict(key=key,field=path,reference=a,observed=b,crossing=crosses,
                                 reason='unresolved residual scheduling difference' if writes else 'unresolved'))
        elif a!=b or type(a)!=type(b):
            diff.append(dict(key=key,field=path,reference=a,observed=b,reason='unresolved'))

    for path in sorted(archived.glob('*/**/*')):
        rel = path.relative_to(archived)
        if rel.parts[0] not in ('budgets','conceptnet') or not str(path).endswith(('.json','.json.gz')):
            continue
        reader = gzip.open if path.suffix=='.gz' else open
        with reader(path,'rt') as f, reader(actual/rel,'rt') as g:
            a,b = json.load(f),json.load(g)
        def blocks(obj):
            if path.name=='controls.json.gz':
                for n,group in obj.items():
                    yield n+'-coverage',[group['coverage']]
                    yield n+'-restore',group['trials']
            elif isinstance(obj,list):
                yield 'rows',obj
            elif 'rows' in obj:
                yield 'rows',obj['rows']
                if 'updates' in obj:
                    yield 'updates',obj['updates']
            else:
                yield 'metadata',[obj]
        left,right = dict(blocks(a)),dict(blocks(b))
        if left.keys()!=right.keys():
            raise ValueError(('blocks',rel))
        for block,rows in left.items():
            fields = ('x','y','sense','kind','depth','paths','cap','operation')
            def indexed(items):
                data = {}
                for r in items:
                    k = tuple(r[k] for k in fields if k in r)
                    if k in data:
                        raise ValueError(('duplicate',rel,k))
                    data[k] = r
                return data
            ref,new = indexed(rows),indexed(right[block])
            if list(ref)!=list(new):
                raise ValueError(('row membership/order',rel,block))
            for k,r in ref.items():
                counts[str(rel)] += 1
                compare(r,new[k],(str(rel),block,*k))
    if sum(counts.values())!=18613:
        raise ValueError(counts)
    summary = dict(counts=counts,differences=diff,maximum_nonwrite_delta=max_error)
    atomic(root/'analysis/reference.json',json.dumps(summary,indent=2))
    with (root/'analysis/reference_timing.csv').open('w') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(['file','field','n','published_median','local_median'])
        for key,rows in timings.items():
            w.writerow([*key,len(rows),*map(median,zip(*rows))])
    return summary
