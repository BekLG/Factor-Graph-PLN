"""Derive decisions from immutable native outputs. Re-run without any engine."""
from collections import Counter, defaultdict
from itertools import groupby
import csv
import json
from statistics import mean, median
from pathlib import Path

import numpy as np

from ..ranking import rank
from .design import read_rows, dump, digest
from .diagnostics import replay
from .study import table, CHUNK, valid


def ratio(a,b):
    return a/b if b else None


def judge(rows, cutoff=.5):
    judged = [r for r in rows if r['label'] is not None]
    answered = [r for r in judged if r['score'] is not None]
    counts = Counter(('t' if bool(r['label'])==(r['score']>=cutoff) else 'f')+
                     ('p' if r['score']>=cutoff else 'n') for r in answered)
    pos = sum(r['label'] for r in judged)
    tp,fp,fn,tn = (counts[key] for key in ('tp','fp','fn','tn'))
    groups = sorted({r['x'] for r in judged})
    ranks = [rank([(round(r['score'],8),r['label']) for r in answered if r['x']==x])
             for x in groups]
    return dict(tp=tp,fp=fp,fn=fn,tn=tn,abstain=len(judged)-len(answered),
                coverage=ratio(len(answered),len(judged)),precision=ratio(tp,tp+fp),
                recall=ratio(tp,pos),answer_recall=ratio(tp,tp+fn),
                f1=ratio(2*tp,pos+tp+fp),answer_f1=ratio(2*tp,2*tp+fp+fn),
                **dict(zip(('mrr','hits1','hits3'),map(mean,zip(*ranks)))))


def interval(values, sources):
    """Resample whole source clusters, weighting each sampled query equally."""
    levels, idx = np.unique(sources,return_inverse=True)
    counts = np.bincount(idx)
    sums = np.bincount(idx,weights=values)
    rng = np.random.default_rng(1977)
    draws = []
    for _ in range(20):
        ix = rng.integers(0,len(levels),(100,len(levels)))
        draws.extend(sums[ix].sum(axis=1)/counts[ix].sum(axis=1))
    lo,hi = np.percentile(draws,[2.5,97.5])
    return dict(n=len(values),clusters=len(levels),delta=mean(values),lo=float(lo),hi=float(hi))


def write(path,rows):
    if not rows:
        raise ValueError(path)
    with path.open('w',newline='') as out:
        writer = csv.DictWriter(out,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),
                                lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def describe(rows):
    answered = [r for r in rows if r['score'] is not None]
    invoked = [r for r in rows if r['status']!='miss']
    ms = [r['ms'] for r in invoked]
    proofs = [r for r in invoked if r['valid']]
    def avg(field):
        values = [r[field] for r in invoked if r.get(field) is not None]
        return mean(values) if values else None
    return dict(n=len(rows),invoked=len(invoked),answered=len(answered),
                hit=sum(r['hit'] for r in rows),historical=sum(r['historical'] for r in rows),
                valid=len(proofs),disjoint=sum(r['disjoint'] for r in proofs),
                replayed=sum(r['replayed'] for r in proofs),mean_score=avg('score'),
                mean_confidence=avg('confidence'),mean_length=avg('length'),
                mean_iterations=avg('iterations'),mean_k=avg('k'),max_k=max((r['k'] for r in invoked),default=0),
                saturated=sum(r['saturated'] for r in invoked),
                over100=sum(t>100 for t in ms),border=sum(abs(r['score']-.5)<=1e-8 for r in answered),
                median_ms=median(ms) if ms else None,p95_ms=float(np.percentile(ms,95)) if ms else None,
                **Counter(r['status'] for r in rows))


def flatten(r,a,arm,clean):
    result = dict(id=r['id'],x=r['x'],y=r['y'],eligible=r['eligible'],
                  label=r.get('label'),kind=r.get('kind'),degree=r.get('degree'),
                  score=None,hit=False,historical=False,status='miss')
    if a is None:
        return result
    if r['id']!=a['id']:
        raise ValueError('job key mismatch')
    score = a['score'] if a['status']=='answer' else None
    ms = a['solve_ms']+a['compile_ms']+r.get('lookup_ms',0)
    proof = a['valid']
    verified = False
    if proof and arm=='PLN':
        recovered = replay(r['x'],r['y'],a['links'],a['stamps'])
        if recovered is not None:
            if max(abs(u-v) for u,v in zip(recovered,[score,a['confidence']]))>1e-8:
                raise ValueError(('proof mismatch',r['id'],recovered,a['raw']))
            verified = True
    iterations = (a['raw'][1] if arm in ('Plugin','Jeffreys') else
                  a.get('selections',a.get('expansions')))
    hit = score is not None and score>=.5
    result.update(status=a['status'],score=score,hit=hit,valid=proof,
                  historical=bool((proof or hit) and ms<=100),ms=ms,k=len(a['links']),
                  iterations=iterations,confidence=a['confidence'] if proof else None,
                  disjoint=a.get('disjoint'),replayed=verified,input=a['input'],
                  length=len(set(a['stamps'])-{0}) if proof else None,
                  saturated=(a.get('budget')=='ran-out' or (arm=='PLN' and iterations>=12)))
    return result


def per_query(rows):
    # The direct query facade accumulates the optional metric counter within
    # a fork. Preserve the raw counter and report its increment.
    previous = 0
    for a in rows:
        if 'metrics' in a:
            current = a['metrics']['expansions']
            if current<previous:
                raise ValueError('unexpected metric reset')
            a['expansions'] = current-previous
            previous = current
        yield a


def read_cell(root,fp,ci,c):
    data = {}
    for offset in range(0,len(c['indices']),CHUNK):
        ids = c['indices'][offset:offset+CHUNK]
        path = root/'extensions'/f'{ci:05}-{offset:04}.gz'
        if not valid(path,fp,len(ids)):
            raise ValueError('incomplete shard '+str(path))
        data.update(zip(ids,per_query(read_rows(path)),strict=True))
    return data


def analyze(root, limit=None):
    dest = root/'analysis'
    config = json.loads((root/'matrix.json').read_text())
    fp = digest((root/'matrix.json').read_bytes())
    summaries, ranks, challenge, stratified, paths, curves, paired = [],[],[],[],[],[],[]
    examples, checks, diagnostics = [],Counter(),[]
    changes = []
    cells = enumerate(config['cells'][:limit])
    for group, group_cells in groupby(cells,lambda t:(t[1]['policy'],t[1]['setting'],t[1]['name'])):
        policy,setting,name = group
        cases = table(root,name)
        stage = cases[0]['stage']
        outputs = {}
        evidence = {}
        for ci,c in group_cells:
            rep,arm = c['rep'],c['arm']
            key = dict(stage=stage,policy=policy,setting=setting,rep=rep,arm=arm)
            data = read_cell(root,fp,ci,c)
            clean = rep!='R1'
            scores = []
            for i,r in enumerate(cases):
                a = data.get(i)
                if rep=='filtered' and i not in data and r['class_selected']:
                    # Identical ordered inputs have one R1 result. Only affected
                    # lists require another invocation for the ablation.
                    row = outputs['R1',arm][i]
                else:
                    row = flatten(r,a,arm,clean)
                if row['status']!='miss':
                    shared = evidence.setdefault((clean,i),row['input'])
                    if shared!=row['input']:
                        raise ValueError(('unpaired evidence',key,i))
                if rep=='R2' and arm in ('Jeffreys','Plugin'):
                    other = outputs['filtered',arm][i]
                    if row['score']!=other['score'] or row['status']!=other['status']:
                        raise ValueError(('proxy mismatch',key,i))
                    checks['proxy_equal'] += 1
                scores.append(row)
                if setting=='S0' and (stage=='ranking' or (r['x']=='cloud' and stage=='prefix101295')):
                    examples.append(dict(**key,id=r['id'],answer=a,decision=row))
                if stage=='edits':
                    changes.append(dict(**key,id=r['id'],score=row['score'],status=row['status'],
                                        ms=row.get('ms'),input=row.get('input')))
            outputs[rep,arm] = scores
            summaries.append(dict(**key,**describe(scores)))
            if stage=='ranking':
                ranks.append(dict(**key,**judge(scores)))
                challenge.extend(dict(**key,**r) for r in scores)
            if stage.startswith(('prefix','cap')):
                for eligible in (True,False):
                    subset = [r for r in scores if r['eligible']==eligible]
                    stratified.append(dict(**key,stratum='eligible' if eligible else 'affected',**describe(subset)))
                if setting=='S0':
                    for lo,hi in [(1,4),(5,8),(9,16),(17,32),(33,64),(65,95)]:
                        sub = [r for r in scores if lo<=r.get('k',0)<=hi]
                        stratified.append(dict(**key,stratum=f'k{lo}-{hi}',**describe(sub)))
            if stage=='paths':
                strata = defaultdict(list)
                for r,row in zip(cases,scores):
                    strata[r['depth'],r['paths'],r['kind'],r['shared']>0].append(row)
                for (depth,num,kind,shared),subset in strata.items():
                    paths.append(dict(**key,depth=depth,paths=num,kind=kind,shared=shared,**describe(subset)))
            values = np.array([r['score'] for r in scores if r['score'] is not None])
            for t in range(1,10):
                counts = dict(n=len(scores),answered=len(values),hits=int((values>=t/10).sum()),
                              border=int((abs(values-t/10)<=1e-8).sum()))
                curves.append(dict(**key,t=t/10,**counts,**(judge(scores,t/10) if stage=='ranking' else {})))
        if stage in ('cap128','prefix101295','cap64'):
            for (rep,arm),rows in outputs.items():
                for ref in (['PLN','Jeffreys'] if rep=='R1' else ['R1','filtered']):
                    baseline = outputs[rep,ref] if rep=='R1' else outputs[ref,arm]
                    if rows is baseline:
                        continue
                    for paired_only in (False,True):
                        pairs = [(r,b) for r,b in zip(rows,baseline)
                                 if not paired_only or (r['eligible'] and r['status']!='miss' and b['status']!='miss')]
                        values = [int(r['hit'])-int(b['hit']) for r,b in pairs]
                        if values:
                            stats = dict(delta=mean(values),n=len(values))
                            if setting=='S0':
                                stats = interval(values,[r['x'] for r,b in pairs])
                            paired.append(dict(stage=stage,policy=policy,setting=setting,rep=rep,
                                               arm=arm,reference=ref,paired=paired_only,**stats))
        if stage=='cap128' and setting=='S0':
            metrics = {arm:describe(rows)['hit'] for (rep,arm),rows in outputs.items() if rep=='R1'}
            print('cap128',metrics,flush=True)
    for filename,rows in [('cells',summaries),('ranking',ranks),('candidates',challenge),
                          ('strata',stratified),('paths',paths),('thresholds',curves),
                          ('paired',paired),('edits',changes)]:
        if rows:
            write(dest/(filename+'.csv'),rows)
    dump(dest/'examples.gz',examples)
    (dest/'audit.json').write_text(json.dumps(checks))


def update_summary(root):
    dest = root/'analysis'
    edits = list(csv.DictReader((dest/'edits.csv').open()))
    expected = {(r['setting'],r['rep'],r['id']):r for r in edits if r['arm']=='Roman'}
    summary = []
    from .design import schedules
    for key in schedules()[:16]:
        for rep in ('R1','filtered','R2'):
            groups = defaultdict(list)
            for a in read_rows(dest/f'live-{key}-{rep}.gz'):
                v = expected[key,rep,a['id']]
                p = a['raw'][0][3][1] if a['raw'] else None
                q = float(v['score']) if v['score'] else None
                groups[a['id'].split('/')[-1]].append((a['compile_ms']+a['solve_ms'],float(v['ms']),
                    int((p is None)!=(q is None)),abs(p-q) if p is not None and q is not None else 0))
            if sum(map(len,groups.values()))!=720:
                raise ValueError('incomplete live edits')
            for op,rows in groups.items():
                live,cold,changed,errors = zip(*rows)
                summary.append(dict(setting=key,rep=rep,arm='Roman',op=op,n=len(rows),
                                    incremental=op in ('insert','grow'),live_ms=median(live),
                                    cold_ms=median(cold),answer_changes=sum(changed),max_error=max(errors),
                                    drift=sum(x>1e-8 for x in errors)))
        for clean in (False,True):
            groups = defaultdict(list)
            for a in read_rows(dest/f'residual-{key}-{int(clean)}.gz'):
                groups[a['id'].split('/')[-1]].append(a)
            if sum(map(len,groups.values()))!=720:
                raise ValueError('incomplete residual edits')
            for op,rows in groups.items():
                summary.append(dict(setting=key,rep='filtered' if clean else 'R1',arm='Residual',
                    op=op,n=len(rows),incremental=op!='initial',
                    live_ms=median(a['warm_ms'] for a in rows),cold_ms=median(a['cold_ms'] for a in rows),
                    answer_changes=sum(a['warm_state']!=a['cold_state'] for a in rows),
                    max_error=max(a['error'] for a in rows),drift=sum(a['error']>1e-8 for a in rows),
                    nonconvergence=sum(a['warm_state']!='Converged' or a['cold_state']!='Converged' for a in rows)))
    write(dest/'updates.csv',summary)


def timing(root):
    dest = root/'analysis'
    result,curves = [],[]
    from .pilot import ARMS
    for stage in ('prefix101295','cap128'):
        indexed = {r['id']:r for r in table(root,stage)}
        for arm in ARMS:
            trials = [r for n in range(3) for r in read_rows(dest/f'repeat-{n}-{arm}-{stage}.gz')]
            times = [r['compile_ms']+r['solve_ms']+indexed[r['id']]['lookup_ms'] for r in trials]
            measurement = dict(stage=stage,arm=arm,calls=len(trials),unique=len({r['id'] for r in trials}),
                cold_load_s=trials[0]['batch']['load'],median_ms=median(times),
                p95_ms=float(np.percentile(times,95)),compile_ms=median(r['compile_ms'] for r in trials),
                solve_ms=median(r['solve_ms'] for r in trials),extract_ms=median(r['extract_ms'] for r in trials),
                peak_mib=max(r['batch']['rss'] for r in trials)/2**20,
                increment_mib=max(r['batch']['rss']-r['batch']['base'] for r in trials)/2**20)
            result.append(measurement)
            for budget in (.5,1,2,5,10,20,50,100,200,1000):
                hits = sum(t<=budget and r['status']=='answer' and r['score']>=.5
                           for t,r in zip(times,trials))
                curves.append(dict(stage=stage,arm=arm,ms=budget,accepted=hits,
                                   calls=len(times),attempts=300))
    write(dest/'repeats.csv',result)
    write(dest/'latency_curves.csv',curves)


def resources(root):
    """Batch wall includes wire preparation, process fork and reading results."""
    m = json.loads((root/'matrix.json').read_text())
    dest = root/'analysis'
    groups = defaultdict(list)
    for ci,c in enumerate(m['cells']):
        for off in range(0,len(c['indices']),CHUNK):
            marker = root/'extensions'/f'{ci:05}-{off:04}.json'
            data = json.loads(marker.read_text())
            groups[c['stage'],c['rep'],c['arm']].append(data)
    rows = []
    for (stage,rep,arm),data in groups.items():
        n = sum(x['n'] for x in data)
        stats = [x['stats'] for x in data]
        wall = sum(x['wall'] for x in stats)
        cold = median(x['load'] for x in stats)
        rows.append(dict(stage=stage,rep=rep,arm=arm,n=n,batches=len(data),
                         worker_seconds=wall,warm_per_s=n/wall,
                         cold_first_batch_per_s=data[0]['n']/(cold+stats[0]['wall']),
                         median_load_s=cold,peak_rss_mib=max(x['rss'] for x in stats)/2**20,
                         increment_mib=max(x['rss']-x['base'] for x in stats)/2**20,
                         prep_s=sum(x['prep'] for x in stats),
                         encode_and_checkpoint_s=sum(x['elapsed']-x['stats']['wall'] for x in data)))
    write(dest/'resources.csv',rows)
    retrieval = []
    for b in json.loads((root/'plan/design.json').read_text())['builds']:
        if b['name']=='edits':
            continue
        cases = table(root,b['name'])
        for p in ['','class_']:
            retrieval.append(dict(**b,typed=bool(p),n=len(cases),
                two=sum(r[p+'two']>0 for r in cases),
                selected=sum(r[p+'selected'] for r in cases),
                reachable=sum(r[p+'reachable'] for r in cases),
                lookup_ms=median(r['lookup_ms'] for r in cases),
                join_ms=median(r[p+'join_ms'] for r in cases),
                selected_walk_ms=median(r[p+'walk_ms'] for r in cases),
                full_walk_ms=median(r[p+'ceiling_ms'] for r in cases)))
    write(dest/'retrieval.csv',retrieval)
