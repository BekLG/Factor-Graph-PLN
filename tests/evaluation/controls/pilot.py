"""Qualification workload. No measurements here enter the main aggregates."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
from time import monotonic

from .design import assign, read_rows, dump, cn, budgets, gzip, digest
from .engines import Worker, prepare, validate, wire

ARMS = ['PLN','Jeffreys','Plugin','Roman']
STAGES = (['prefix'+str(n) for n in cn.SIZES] + ['cap'+str(n) for n in budgets.CAPS]
          + ['ranking','paths','edits'])


def check_design(plan, archive):
    for stage in STAGES:
        rows = list(read_rows(plan/(stage+'.gz')))
        if stage == 'ranking':
            ref = json.loads((archive/'budgets/ranking.json').read_text())['rows']
        elif stage == 'paths':
            ref = json.load(gzip.open(archive/'budgets/paths.json.gz'))
        elif stage == 'edits':
            ref = json.load(gzip.open(archive/'budgets/changes.json.gz'))[::5]
            rows = rows[1::6]
        elif stage.startswith('cap'):
            ref = json.load(gzip.open(archive/f'budgets/{stage[3:]}.json.gz'))
        else:
            ref = json.load(gzip.open(archive/f'conceptnet/{stage[6:]}.json.gz'))['rows']
        for r,a in zip(rows,ref,strict=True):
            if (r['x'],r['y']) != (a['x'],a['y']):
                raise ValueError(r['id'])
            if stage == 'paths':
                ok = r['ids']==[e[0] for e in a['links']] and r['zeros']==[e[0] for e in a['links'] if not e[3]]
            elif stage == 'edits':
                ok = set(r['ids'])==set(a['edges']) and r['extra']==a['extra'] and r['cap']==a['cap']
            else:
                ok = r['ids']==a['edges'] and r['selected']==('bp' in a)
            if not ok:
                raise ValueError(r['id'])


def workload(plan, records, stage, setting, rep, sample):
    from .design import inputs
    rows = list(read_rows(plan/(stage+'.gz')))
    if stage == 'edits':
        rows = rows[:12]
    elif stage == 'paths':
        rows = rows[::43]
    elif stage != 'ranking':
        rows = [r for r in rows if r['pair'] in sample]
        if len(rows)!=100:
            raise ValueError('pilot size')
    mapping = assign(setting)
    jobs = [(r['id'],prepare(r['x'],r['y'],inputs(r,records,mapping,rep=='R2'),rep=='R2'))
            for r in rows if r['class_selected' if rep=='R2' else 'selected']]
    return len(rows),jobs


def measure(root):
    plan, dest = root/'plan',root/'pilot'
    dest.mkdir(exist_ok=True)
    check_design(plan,root/'reproduction')
    sample = set(json.loads((plan/'design.json').read_text())['pilot'])
    records = {r['i']:r for r in read_rows(plan/'source.gz')}
    stats = []
    for arm in ARMS:
        with Worker(arm) as worker:
            for setting in ['S0','S3-0']:
                for rep in ['R1','R2']:
                    for stage in ['prefix101295','cap128','ranking','paths','edits']:
                        count, pairs = workload(plan,records,stage,setting,rep,sample)
                        key = '-'.join([arm,setting,rep,stage])
                        results = []
                        for i in range(0,len(pairs),40):
                            ids,jobs = zip(*pairs[i:i+40])
                            answers = worker.run(jobs)
                            results.extend(dict(row,id=name) for name,row in zip(ids,answers))
                            stats.append(dict(key=key,arm=arm,rep=rep,stage=stage,setting=setting,
                                              offset=i,n=len(jobs),attempts=count,**worker.stats))
                        dump(dest/(key+'.gz'),results)
                        print(key,len(results),count,worker.stats,flush=True)
                        (dest/'measure.json').write_text(json.dumps(stats,indent=1))
    for workers in (1,2,4):
        with ThreadPoolExecutor(workers) as pool, ExitStack() as stack:
            engines = list(pool.map(lambda _:stack.enter_context(Worker('Roman')),range(workers)))
            _,pairs = workload(plan,records,'cap128','S0','R1',sample)
            jobs = [j for _,j in pairs[:40]]
            t = monotonic()
            outputs = list(pool.map(lambda w:w.run(jobs),engines))
            rate = workers*len(jobs)/(monotonic()-t)
            original = list(read_rows(dest/'Roman-S0-R1-cap128.gz'))
            for rows in outputs:
                if any(a['raw']!=b['raw'] for a,b in zip(rows,original)):
                    raise ValueError('process isolation')
            print('scaling',workers,rate,flush=True)
            (dest/f'scale{workers}.json').write_text(json.dumps(dict(workers=workers,rate=rate,
                                rss=[w.peak for w in engines])))
