"""Independent file readers for import checks. No held-out inference."""
from collections import Counter
from importlib.metadata import version
from itertools import product
from math import prod
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import gzip
import json

from .catalog import fixture
from .imported import models


def align(scope,shape,foreign,flat):
    """Reindex a flat reference table without relying on the importer's strides."""
    if (len(foreign)!=len(scope) or set(foreign)!=set(scope)
            or len(flat)!=prod(shape)):
        raise ValueError('different axes or dimensions')
    if foreign==scope:
        yield from flat
        return
    axes=[scope.index(x) for x in foreign]
    for states in product(*(range(n) for n in shape)):
        offset=0
        for i in axes:
            offset=offset*shape[i]+states[i]
        yield flat[offset]


def compare_bif(model,reader):
    if len(model.variables)!=reader.size():
        raise ValueError('different variable count')
    for name,states in model.domains.items():
        actual=reader.variableFromName(name)
        if tuple(actual.labels())!=states:
            raise ValueError(f'domain order: {name}')
    error=0.
    total=0
    for f in model.factors:
        table=reader.cpt(f.child)
        # pyAgrum's tensor names start at the innermost dimension.
        values=align(f.scope,model.shape(f),tuple(reversed(table.names)),
                     table.toarray().ravel().tolist())
        for a,b in zip(f.values,values):
            if (a==0)!=(b==0):
                raise ValueError(f'structural zero mismatch {model.source} {f.source} {f.scope} {table.names} {a} {b}')
            error=max(error,abs(a-b)/max(1,abs(a),abs(b)))
            total+=1
    return total,error


def compare_uai(model, factors):
    if len(factors)!=len(model.factors):
        raise ValueError('different factor count')
    total=0
    for f,ref in zip(model.factors,factors):
        axes=tuple(map(str,ref.vars))
        if ref.table.shape!=tuple(len(model.domains[x]) for x in axes):
            raise ValueError('different cardinalities')
        values=align(f.scope,model.shape(f),axes,ref.table.ravel())
        if any(a!=b for a,b in zip(f.values,values)):
            raise ValueError(f'UAI mismatch {model.source} factor {f.source}')
        total+=len(f.values)
    return total,0.


def probabilities(model):
    """Enumerate only independent switches upstream of each Boolean query."""
    import numpy as np
    nodes={f.child:f for f in model.factors}
    for target in model.queries:
        needed={target}
        for f in reversed(model.factors):
            if f.child in needed:
                needed.update(f.scope[:-1])
        choices=sorted(x for x in needed if x.startswith('@choice'))
        if len(choices)>20:
            raise ValueError('fixture exceeds exact check budget')
        world=np.arange(1<<len(choices))
        weights=np.ones(len(world))
        state={}
        for i,x in enumerate(choices):
            state[x]=(world>>i)&1
            weights*=np.array(nodes[x].values)[state[x]]
        for f in model.factors:
            if f.child not in needed or f.child in state:
                continue
            index=0
            for parent in f.scope[:-1]:
                index=2*index+state[parent]
            values=np.array(f.values)[2*index+1]
            if not np.all((values==0)|(values==1)):
                raise ValueError('expected deterministic gate')
            state[f.child]=values.astype(int)
        yield target,float(np.sum(weights*state[target]))


def check(cache,output):
    import pyagrum
    from pygms.filetypes import readUai, readEvidence14
    from problog import get_evaluatable
    from problog.program import PrologString
    results=[]
    with TemporaryDirectory() as tmp:
        for row,m in models(cache):
            path=cache/row['file']
            task=row['task']
            if task=='ProbLog':
                answers=get_evaluatable().create_from(PrologString(fixture(path.read_text()).decode())).evaluate()
                reference={str(k):v for k,v in answers.items()}
                predicted=dict(probabilities(m))
                if set(reference)!=set(predicted):
                    raise ValueError('different query atoms')
                total=len(predicted)
                error=max(abs(v-reference[k]) for k,v in predicted.items())
            elif task=='BIF':
                target=Path(tmp)/'network.bif'
                target.write_bytes(gzip.decompress(path.read_bytes()))
                total,error=compare_bif(m,pyagrum.loadBN(str(target),verbose=False))
            else:
                target=Path(tmp)/'network.uai'
                with ZipFile(path) as z:
                    target.write_bytes(z.read(row['member']))
                    evidence=Path(tmp)/'network.uai.evid'
                    evidence.write_bytes(z.read(row['member']+'.evid'))
                if {int(x):i for x,i in m.evidence}!=readEvidence14(str(evidence)):
                    raise ValueError('different evidence')
                total,error=compare_uai(m,readUai(str(target)))
            if not error <= (1e-6 if task=='BIF' else 1e-12):
                raise ValueError(f'{m.source}: error {error}')
            results.append(dict(id=m.source,task=task,checked=total,error=error))
            if len(results)%50==0:
                print(len(results),m.source,flush=True)
    output.mkdir(exist_ok=True,parents=True)
    record=dict(versions={p:version(p) for p in ('pyagrum','problog','numpy','pygms')},rows=results)
    (output/'import-check.json').write_text(json.dumps(record,indent=2)+'\n')
    print(Counter(r['task'] for r in results),max(r['error'] for r in results))
