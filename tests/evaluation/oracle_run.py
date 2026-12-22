"""Development-only reference coverage for pinned BIF and UAI inputs."""
from collections import Counter
import gzip
import json
from math import prod
import platform

from .external import external
from .imported import models
from .overlap import compare
from .rational import enumerate_model
from .splits import write


def collect(row, model):
    if (row['split']!='development' or row['status']!='include' or
            row['task'] not in ('BIF','MAR','PR') or row['id']!=model.source):
        raise ValueError('only included development networks may be cross-checked')
    import numpy as np
    from .uai_tuning import solve, Budget

    results = []
    def record(source, version, precision, conversion, z=None, p=None, reason=None):
        item = dict(source=source, version=version, precision=precision, conversion=conversion)
        if reason:
            item.update(status='unknown', reason=reason)
        elif p is None:
            item.update(status='impossible',reason='zero mass')
        else:
            item.update(status='exact', ln_z=z, rows=p)
        results.append(item)

    rational = ('enumeration',platform.python_version(),'decimal rational, float64 output',
                'projected dense factors')
    if prod(map(len, model.domains.values())) <= 1_000_000:
        record(*rational, *enumerate_model(model))
    else:
        record(*rational, reason='joint exceeds 1000000 assignments')

    local = ('numpy-ve',np.__version__,'float64','log-space conditioned tables')
    try:
        z, p, _ = solve(model)
        if p is not None:
            for x,i in model.evidence:
                p[x] = [float(i==j) for j in range(len(model.domains[x]))]
        record(*local,z,p)
    except Budget as exc:
        record(*local,reason=str(exc))

    if len(model.variables)<=100 and results[-1]['status']=='exact':
        results.append(external('pgmpy',model))
    else:
        results.append(dict(source='pgmpy',status='unknown',
                            reason='development pilot requires <=100 variables and feasible dense plan'))
    results.append(external('libdai',model))
    return results


def prepare(cache, output):
    cases = {}
    answers = {}
    for task in ('BIF','MAR','PR'):
        for row,model in models(cache, 'development', task):
            key = (row['model'], row.get('evidence'))
            if key not in cases:
                results = collect(row,model)
                answers[row['id']] = results
                sources = [{k:v for k,v in a.items() if k!='rows'} for a in results]
                cases[key] = dict(id=row['id'], model=key[0], evidence=key[1], inputs={},
                                  sources=sources, overlaps=compare(results))
                if len(cases)%10 == 0:
                    print(len(cases),model.source,flush=True)
            cases[key]['inputs'][task] = row['id']
    summary = Counter((a['source'],a['status']) for case in cases.values() for a in case['sources'])
    print(summary, flush=True)
    report = dict(counts={f'{s}/{k}':v for (s,k),v in summary.items()}, cases=list(cases.values()))
    write(output,'references.json',report)
    data = json.dumps(answers,sort_keys=True,allow_nan=False,separators=(',',':')).encode()
    (output/'reference-answers.json.gz').write_bytes(gzip.compress(data,mtime=0))
    from .reference_policy import coverage
    coverage(output)
