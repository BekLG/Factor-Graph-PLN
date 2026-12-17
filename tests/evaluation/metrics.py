"""Seed-level measurements. Retain failures and unscored targets."""
from collections import defaultdict
from math import ceil
from random import Random
from statistics import mean, median
import gzip
import json
import resource
import sys

from .cases import CAP, cells, designs, make, seeds
from .methods import numerical, oracle, petta
from .workloads import PHASES, MODES


def peak(child):
    usage = resource.getrusage(resource.RUSAGE_CHILDREN if child else resource.RUSAGE_SELF)
    return int(usage.ru_maxrss / (1024 if sys.platform == 'darwin' else 1))


def run_group(execute, cfg, draws, workload):
    items, refs = [], {}
    for seed in draws:
        for phase in PHASES:
            data = make(cfg,seed,phase=='update')
            items.append(data)
            if phase != 'warm':
                refs[seed,phase=='update'] = oracle(data)
    measured = iter(petta(execute,items,workload))
    for seed in draws:
        rows = numerical(cfg,seed,workload)
        for phase in PHASES:
            for _ in range(1 + (len(MODES) if items[0]['native'] else 0)):
                rows.append(dict(next(measured),phase=phase))
        for row in rows:
            ref = refs[seed,row['phase']=='update']
            child = row['method'].startswith('pln_') or row['method']=='hybrid'
            truth = ref['p'][-1:] if workload=='single' else ref['p']
            if len(row['p']) != len(truth):
                raise ValueError('unmatched targets')
            errors = [abs(a-b) for a,b in zip(row['p'],truth) if a is not None]
            yield dict(row,case=cfg['name'],seed=seed,workload=workload,
                       peak_kib=peak(child),source=ref['source'],truth=truth,
                       exact_logz=ref['logz'],mae=mean(errors) if errors else None)


def summarize(rows):
    times = sorted(r['ms'] for r in rows)
    def average(key):
        values = [r[key] for r in rows if r.get(key) is not None]
        return mean(values) if values else None
    return dict(runs=len(rows), median=median(times),p95=times[ceil(.95*len(times))-1],
                solves_s=1000/mean(times) if sum(times) else None,
                peak_kib=max(r['peak_kib'] for r in rows),
                failures=sum(r['status']=='Limit' for r in rows),
                timeouts=sum(r['status']=='Timeout' for r in rows),
                abstentions=sum(r['p'].count(None) for r in rows),
                targets=sum(len(r['p']) for r in rows),
                proofs=sum(bool(a) for r in rows for a in r.get('proofs',[])),
                matches=sum(r.get('matches',0) for r in rows),
                reads=average('reads'),updates=average('updates'),mae=average('mae'))


def paired(left,right,key):
    # Paired percentile bootstrap of the mean difference, within one design.
    def by_seed(rows):
        return {r['seed']:r[key] for r in rows if r.get(key) is not None}
    a,b = by_seed(left),by_seed(right)
    diff = [a[k]-b[k] for k in sorted(a.keys() & b.keys())]
    if not diff:
        return None
    rng = Random(871)
    means = sorted(sum(rng.choices(diff,k=len(diff)))/len(diff) for _ in range(1000))
    return mean(diff), means[24], means[974]


def groups(rows):
    result = defaultdict(list)
    for r in rows:
        result[r['case'],r['workload'],r['phase'],r['method']].append(r)
    return result


def write(path, rows):
    with gzip.open(path,'wt') as out:
        for row in rows:
            out.write(json.dumps(row,allow_nan=False,separators=(',',':'))+'\n')


def read(path):
    with gzip.open(path,'rt') as stream:
        return [json.loads(s) for s in stream]


def collect(execute,folder):
    folder.mkdir(parents=True,exist_ok=True)
    manifest = dict(seeds=seeds(),input_cap=CAP,designs=[],python=sys.version,platform=sys.platform)
    for cfg in designs():
        size = cells(make(cfg,1)['fs'])
        manifest['designs'].append(dict(cfg,cells=size,admitted=size<=CAP))
        if size > CAP:
            print('STOP',cfg['name'],size,'entries',flush=True)
            break
        for workload in ('single','all'):
            rows = list(run_group(execute,cfg,seeds(),workload))
            write(folder / (cfg['name']+'-'+workload+'.jsonl.gz'), rows)
            print(cfg['name'],workload,len(rows),'runs',flush=True)
    (folder/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    summary(folder)


def summary(folder):
    import csv
    all_rows = [r for file in sorted(folder.glob('*-single.jsonl.gz')) + sorted(folder.glob('*-all.jsonl.gz')) for r in read(file)]
    grouped = groups(all_rows)
    records = []
    for (case, workload, phase, method),rows in sorted(grouped.items()):
        if len(rows) != len(seeds()) or {r['seed'] for r in rows} != set(seeds()):
            raise ValueError(f'incomplete group {case} {workload} {phase} {method}')
        baseline = grouped[case,workload,phase,'sync']
        record = dict(case=case,workload=workload,phase=phase,method=method,**summarize(rows))
        for key in ('ms','mae'):
            values = paired(rows,baseline,key)
            for suffix,value in zip(('diff','lo','hi'),values or (None,)*3):
                record[key+'_'+suffix] = value
        records.append(record)
    with (folder/'summary.csv').open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=records[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)
    return all_rows
