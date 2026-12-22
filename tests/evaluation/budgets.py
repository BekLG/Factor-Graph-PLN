"""Full-index PeTTa sweep. Each budget is timed independently."""
import csv
import gzip
import json
from collections import Counter
from statistics import median
from subprocess import TimeoutExpired
from .conceptnet import read, split, index, retrieve, measure, elapsed, perf_counter, DEADLINE

CAPS = (16,32,64,128,256,512,1024)


def requests(facts, caps):
    held, goals = split(facts)
    graph = index(facts, held)
    for cap in caps:
        for x,y in goals:
            start = perf_counter()
            edges = retrieve(graph,x,cap)
            ms = elapsed(start)
            selected = sum(e[3]==y for e in edges)
            meta = dict(cap=cap,x=x,y=y,edges=[e[0] for e in edges],paths=selected,lookup_ms=ms)
            yield meta, (x,y,edges) if selected else None


def classify(row, arm, lookup):
    if arm not in row:
        return row.get('failure','error')
    if row[arm+'_ms']+lookup > DEADLINE:
        return 'timeout'
    if arm=='pln':
        return 'hit' if row[arm] else 'abstain'
    if row['bp_status']!='Converged':
        return 'limit'
    return 'hit' if row['bp']>=.5 else 'below'


def batch(execute, jobs):
    if not jobs:
        return
    try:
        values = measure(execute,[j for _,j in jobs])
        if len(values)!=len(jobs):
            raise ValueError('incomplete batch')
    except (RuntimeError, ValueError, TimeoutExpired, IndexError, StopIteration) as exc:
        if len(jobs)>1:
            mid = len(jobs)//2
            batch(execute,jobs[:mid])
            batch(execute,jobs[mid:])
            return
        values = [dict(failure='timeout' if isinstance(exc,TimeoutExpired) else 'error',
                       detail=str(exc)[-300:])]
    for (row,_),value in zip(jobs,values):
        row.update(value)


def sweep(execute, path, folder):
    from itertools import groupby
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/'summary.csv').open('w',newline='') as out:
        writer = None
        for cap,items in groupby(requests(list(read(path)),CAPS),lambda pair:pair[0]['cap']):
            pairs=list(items)
            jobs=[pair for pair in pairs if pair[1]]
            print('Cap',cap,'retrieved',len(jobs),flush=True)
            for i in range(0,len(jobs),40):
                batch(execute,jobs[i:i+40])
            for arm in ('pln','bp'):
                statuses=Counter()
                times=[]
                for row,job in pairs:
                    status=classify(row,arm,row['lookup_ms']) if job else 'miss'
                    row[arm+'_outcome']=status
                    statuses[status]+=1
                    if arm in row:
                        times.append(row[arm+'_ms']+row['lookup_ms'])
                summary=dict(cap=cap,arm=arm,median_ms=median(times) if times else None,
                             max_edges=max(len(r['edges']) for r,_ in pairs))
                for status in ('hit','miss','abstain','below','timeout','limit','error'):
                    summary[status]=statuses[status]
                if writer is None:
                    writer=csv.DictWriter(out,fieldnames=list(summary),lineterminator='\n')
                    writer.writeheader()
                writer.writerow(summary)
                print(summary,flush=True)
            with gzip.open(folder/f'{cap}.json.gz','wt') as f:
                json.dump([r for r,_ in pairs],f)
            out.flush()
