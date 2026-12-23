"""Derive matched native contrasts, seed ranges and source-level ranking intervals."""
from collections import Counter, defaultdict
from math import comb
from statistics import mean, median
import json

from ..controls.analysis import interval, judge, read_cell, write
from ..controls.assurance import balance
from ..controls.design import digest
from ..controls.diagnostics import replay
from ..controls.engines import validate,wire
from ..controls.pilot import ARMS
from ..controls.report import load
from ..controls.sensitivity import CUTS
from ..controls.study import table
from .native import cases, design, execute, job, ranks, source

ALL = ['PLN','expanded',*ARMS[1:]]


def accepted(r):
    return r.get('status')=='answer' and r['score']>=.5


def native_rows(root):
    records = source(root)
    matrix = root/'matrix.json'
    fp = digest(matrix.read_bytes())
    cfg = json.loads(matrix.read_text())
    index = {(c['policy'],c['stage'],c['setting'],c['rep']):(ci,c)
             for ci,c in enumerate(cfg['cells']) if c['arm']=='PLN'}
    data,paired,ranked,curves,filters,individual = [],[],[],[],[],[]
    positives = {}
    candidates = []
    for config in design():
        policy,setting,stage,clean = config
        rep = 'filtered' if clean else 'R1'
        fields = dict(policy=policy,setting=setting,stage=stage,rep=rep)
        trials = cases(root,config)
        expanded = execute(root,records,config)
        old = {}
        if not setting.startswith('conf-'):
            for representation in (['R1','filtered'] if clean else ['R1']):
                ci,c = index[policy,stage,setting,representation]
                rows = read_cell(root,fp,ci,c)
                old.update({v['id']:v for v in rows.values()})
        else:
            from ..controls.design import read_rows
            old = {r['id']:r for p in (root/'followup/results').glob(
                'confidence_PLN_'+setting[5:]+'_*.gz') for r in read_rows(p)}
        metrics = Counter()
        rank_records = []
        answers = []
        grouped = defaultdict(list)
        for t in trials:
            k = t['id']
            a = expanded.get(k,{})
            supported = t['class_selected' if clean else 'selected']
            if bool(a)!=supported:
                raise ValueError('wrong support')
            b = old[k] if supported else {}
            if a:
                j = job(t,records,setting,clean)
                if not setting.startswith('conf-') and (b['links']!=j['links'] or b['names']!=j['names']):
                    raise ValueError('seed or evidence mismatch')
                if b.get('evidence',[e[0] for e in j['links']])!=[e[0] for e in j['links']]:
                    raise ValueError('seed or evidence mismatch')
                check = validate('PLN',j,wire('PLN',j,0),a.copy())
                if any(check[f]!=a[f] for f in ('status','stamps','valid','score','confidence','selections')):
                    raise ValueError('invalid payload')
                if a['valid']:
                    expected = replay(t['x'],t['y'],j['links'],a['stamps'])
                    if expected and max(abs(x-y) for x,y in zip(expected,[a['score'],a['confidence']]))>1e-9:
                        raise ValueError('proof arithmetic')
                metrics.update(returned=bool(a['raw']),valid=bool(a['valid']),disjoint=bool(a.get('disjoint')),
                    below=bool(a['valid']) and not accepted(a),accepted=accepted(a),no_proof=not a['raw'],
                    invalid=a['status']=='invalid_proof',pruned=a['pruned']>0,evicted=a['evicted']>0,
                    exhausted=a['remaining']==0,default_valid=bool(b['valid']),default_accepted=accepted(b),
                    gained=bool(a['valid'] and not b['valid']),lost=bool(b['valid'] and not a['valid']),
                    recovered_accepted=bool(accepted(a) and not b['valid']),
                    recovered_below=bool(a['valid'] and not b['valid'] and not accepted(a)),
                    lost_accepted=accepted(b) and not accepted(a),gained_accepted=accepted(a) and not accepted(b))
                if a['valid'] and b['valid']:
                    metrics.update(changed_path=a['stamps']!=b['stamps'],
                                   changed_strength=abs(a['score']-b['score'])>1e-12,
                                   changed_confidence=abs(a['confidence']-b['confidence'])>1e-12)
            if stage=='ranking':
                rank_records.append(dict(x=t['x'],id=k,kind=t['kind'],label=t['label'],
                                         score=a.get('score') if a.get('valid') else None))
            else:
                individual.append(dict(**fields,id=k,eligible=t['eligible'],support=supported,
                    old=b.get('score'),new=a.get('score'),old_conf=b.get('confidence'),
                    new_conf=a.get('confidence'),old_stamps=b.get('stamps'),new_stamps=a.get('stamps')))
                answers.append((t,accepted(b),accepted(a),bool(b.get('valid')),bool(a.get('valid'))))
        if len(expanded)!=metrics['valid']+metrics['no_proof']+metrics['invalid']:
            raise ValueError('proof totals')
        reused = len(expanded) if config==('fixed','S0','cap128',False) else 0
        data.append(dict(**fields,n=len(trials),support=len(expanded),miss=len(trials)-len(expanded),
            reused=reused,calls=len(expanded)-reused,solve_s=sum(r['solve_ms'] for r in expanded.values())/1000,
            median_ms=median(r['solve_ms'] for r in expanded.values()),
            peak_mib=max(r['rss'] for r in expanded.values())/2**20,**metrics))
        if stage=='ranking':
            candidates.extend(dict(**fields,**r) for r in rank_records)
            ranked.append(dict(**fields,**ranks(rank_records)))
            for r in rank_records:
                grouped[r['x']].append(r)
            if setting=='S0':
                paired.extend(rank_contrasts(root,grouped,rep))
        else:
            positives[policy,setting,rep] = answers
        for cut in CUTS:
            curves.append(dict(**fields,cut=cut,n=len(trials),accepted=sum(
                bool(r['valid'] and r['score']>=cut) for r in expanded.values()),
                **(judge(rank_records,cut) if rank_records else {})))
    for setting in [x[1] for x in positives if x[0]=='fixed' and x[2]=='R1']:
        both = list(zip(positives['fixed',setting,'R1'],positives['fixed',setting,'filtered'],strict=True))
        for group,predicate in [('all',lambda t:True),('class',lambda t:t['eligible']),
                                ('retained',lambda t:t['class_selected']),('lost',lambda t:not t['class_selected'])]:
            subset = [(u,v) for u,v in both if predicate(u[0])]
            if any(u[0]['id']!=v[0]['id'] for u,v in subset):
                raise ValueError('filter pairing')
            for i,measure in [(1,'accepted'),(3,'proof')]:
                row = dict(setting=setting,population=group,measure=measure,n=len(subset))
                for k,arm in enumerate(('default','expanded'),i):
                    counts = Counter((u[k],v[k]) for u,v in subset)
                    row.update({arm+'_'+name:counts[pair] for name,pair in zip(
                        ('retained','gained','lost','neither'),[(True,True),(False,True),(True,False),(False,False)])})
                    row[arm+'_delta'] = counts[False,True]-counts[True,False]
                row['interaction'] = row['expanded_delta']-row['default_delta']
                filters.append(row)
    dest = root/'finalization/analysis'
    for name,rows in [('native',data),('transitions',filters),('ranking',ranked),('rank_pairs',paired),
                      ('candidates',candidates),('thresholds',curves),('paired_queries',individual)]:
        write(dest/(name+'.csv'),rows)
    balance(sum(r['n'] for r in data),sum(r['calls'] for r in data),sum(r['reused'] for r in data),
            sum(r['miss'] for r in data))
    return data,ranked


def rank_contrasts(root,groups,rep):
    old = [r for r in load(root/'analysis/candidates.csv') if (r['rep'],r['policy'],r['setting'])==
           (rep,'fixed','S0') and r['label']]
    for arm in ARMS:
        dif = []
        for x,group in groups.items():
            reference = [dict(x=x,label=int(r['label']),score=float(r['score']) if r['score'] else None)
                         for r in old if r['arm']==arm and r['x']==x]
            if len(reference)!=len(group):
                raise ValueError('ranking denominator')
            dif.append(judge(group)['mrr']-judge(reference)['mrr'])
        wins,losses = sum(d>0 for d in dif),sum(d<0 for d in dif)
        n = wins+losses
        p = min(1.,2*sum(comb(n,k) for k in range(min(wins,losses)+1))/2**n)
        yield dict(rep=rep,reference=arm,wins=wins,losses=losses,ties=len(dif)-n,
                   sign_p=p,bonferroni_8=min(1.,8*p),**interval(dif,list(groups)))


def report(root):
    data,ranked = native_rows(root)
    expanded = [r for r in data if r['stage']=='cap128']
    d = root/'finalization/analysis'
    old = load(root/'analysis/cells.csv')
    prior = [dict(**r,returned=int(r['answered']),accepted=int(r['hit']),
                  below=int(r['answered'])-int(r['hit']),missing=int(r['invoked'])-int(r['answered']))
             for r in old if r['stage']=='cap128' and r['rep']!='R2' and r['policy']=='fixed']
    prior.extend(dict(r,arm='expanded',missing=r['support']-r['valid'])
                 for r in expanded if r['policy']=='fixed')
    summary = []
    for rep in ('R1','filtered'):
        for setting in ('S0','S1','S2','S3'):
            for arm in ALL:
                group = [r for r in prior if r['arm']==arm and r['setting'].startswith(setting) and r['rep']==rep]
                if len(group)!=(1 if setting=='S0' else 5):
                    raise ValueError('unpaired seeds')
                row = dict(rep=rep,setting=setting,arm=arm,n=1200,miss=int(group[0]['miss'] or 0))
                for metric in ('returned','accepted','below','missing'):
                    values = [int(r[metric]) for r in group]
                    row.update({metric:mean(values),metric+'_min':min(values),metric+'_max':max(values)})
                summary.append(row)
    write(d/'stv.csv',summary)
    comparison = []
    times = {r['mode']:r for r in load(root/'followup/analysis/comparison.csv')}
    for arm in ALL:
        t = times[{'PLN':'q10-s12-original','expanded':'q128-s96-b256-original'}.get(arm,arm)]
        row = dict(arm=arm)
        for s in summary:
            if s['arm']==arm:
                row[s['rep']+'_'+s['setting']] = s['accepted']
                if s['rep']=='R1' and s['setting']=='S3':
                    row['S3_returned'] = s['returned']
        ranking = ranked if arm=='expanded' else load(root/'analysis/ranking.csv')
        score, = [r for r in ranking if r.get('arm',arm)==arm and r['rep']=='R1'
                  and r['policy']=='fixed' and r['setting']=='S0']
        row.update(precision=score['precision'],mrr=score['mrr'])
        row.update({k:t[k] for k in ('median','mean','p95','accepted_5','accepted_100','peak_mib')})
        if arm in ('PLN','expanded'):
            row['peak_mib'] = max(int(r['peak'])/2**20 for r in load(d/'memory.csv')
                                  if r['arm']==('default' if arm=='PLN' else arm))
        comparison.append(row)
    write(d/'headline.csv',comparison)
    contrasts = defaultdict(list)
    for r in load(d/'paired_queries.csv'):
        if r['policy']=='fixed':
            for metric in ('returned','accepted'):
                def outcome(v):
                    return int(bool(v) and (metric=='returned' or float(v)>=.5))
                contrasts[r['rep'],r['setting'][:2],metric].append(
                    (r['id'].split('/')[1],outcome(r['new'])-outcome(r['old'])))
    write(d/'contrasts.csv',[dict(rep=rep,setting=setting,metric=metric,
          **interval([v for x,v in rows],[x for x,v in rows]))
          for (rep,setting,metric),rows in contrasts.items()])
