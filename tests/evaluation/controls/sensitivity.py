"""Re-score frozen outcomes, preserving missing answers and paired groups."""
from collections import Counter, defaultdict
import json
from math import comb
from statistics import mean

import numpy as np

from ..ranking import rank
from .analysis import interval, judge, read_cell, write
from .assurance import balance
from .design import digest, read_rows
from .pilot import ARMS
from .report import load
from .study import shards, table, valid

CUTS = sorted({n/100 for n in [5,10,20,30,40,*range(45,56),60,70,80,90]})


def ranking(a,dest):
    original = [r for r in load(a/'candidates.csv') if
                (r['setting'],r['rep'],r['policy'])==('S0','R1','fixed')]
    rows,summary,contrasts = [],[],[]
    scores = {}
    for arm in ARMS:
        data = [r for r in original if r['arm']==arm and r['label']]
        groups = sorted({r['x'] for r in data})
        for scope in ('complete','retrieved','answered'):
            group_scores = []
            for x in groups:
                group = [r for r in data if r['x']==x and
                         (scope=='complete' or (r['status']!='miss' if scope=='retrieved' else r['score']))]
                pairs = [(round(float(r['score']),8),int(r['label'])) for r in group if r['score']]
                value = rank(pairs)[0]
                if value!=rank(pairs[::-1])[0]:
                    raise ValueError('order dependent')
                pos = next((s for s,y in pairs if y),None)
                row = dict(arm=arm,scope=scope,x=x,candidates=len(group),answered=len(pairs),
                           expected=value,optimistic=0.,pessimistic=0.)
                if pos is not None:
                    row.update(optimistic=1/(1+sum(s>pos for s,_ in pairs)),
                               pessimistic=1/sum(s>=pos for s,_ in pairs))
                rows.append(row)
                group_scores.append(value)
            selected = rows[-len(groups):]
            ci = interval(group_scores,groups)
            summary.append(dict(arm=arm,scope=scope,candidates=sum(r['candidates'] for r in selected),
                                answered=sum(r['answered'] for r in selected),
                                optimistic=mean(r['optimistic'] for r in selected),
                                pessimistic=mean(r['pessimistic'] for r in selected),**ci))
            if scope=='complete':
                scores[arm] = group_scores
    for a,b in [('Jeffreys','PLN'),('Jeffreys','Plugin'),('Jeffreys','Roman'),('Roman','PLN')]:
        dif = [x-y for x,y in zip(scores[a],scores[b],strict=True)]
        wins,losses = sum(v>0 for v in dif),sum(v<0 for v in dif)
        n = wins+losses
        p = min(1.,2*sum(comb(n,k) for k in range(min(wins,losses)+1))/2**n)
        contrasts.append(dict(left=a,right=b,wins=wins,losses=losses,ties=len(dif)-n,
                              sign_p=p,**interval(dif,groups)))
    write(dest/'rank_groups.csv',rows)
    write(dest/'rank.csv',summary)
    write(dest/'rank_pairs.csv',contrasts)


def distribution(rows,field):
    values = [r[field] for r in rows if r.get(field) is not None]
    return {f'{field}_{p}':float(np.percentile(values,p)) for p in (0,10,50,90,100)} if values else {}


def sensitivity(root):
    dest = root/'followup/analysis'
    a = root/'analysis'
    ranking(a,dest)
    fp = digest((root/'matrix.json').read_bytes())
    config = json.loads((root/'matrix.json').read_text())
    candidates = defaultdict(list)
    for r in load(a/'candidates.csv'):
        if r['rep']=='R1':
            candidates[r['policy'],r['setting'],r['arm']].append(dict(
                x=r['x'],kind=r['kind'],label=int(r['label']) if r['label'] else None,
                score=float(r['score']) if r['score'] else None))
    curves,details = [],[]
    cells = load(a/'cells.csv')
    for ci,c in enumerate(config['cells']):
        if c['stage']!='cap128' or c['rep']!='R1':
            continue
        key = {k:c[k] for k in ('policy','setting','arm')}
        rows = list(read_cell(root,fp,ci,c).values())
        judged = candidates[c['policy'],c['setting'],c['arm']]
        scores = [r['score'] for r in rows if r['status']=='answer']
        counts = Counter(r['status'] for r in rows)
        n = len(table(root,c['name']))
        hits = sum(s>=.5 for s in scores)
        if hits!=int(cells[ci]['hit']) or len(scores)!=int(cells[ci]['answered']):
            raise ValueError('raw mismatch')
        details.append(dict(**key,n=n,miss=n-len(rows),no_result=counts['no_proof']+counts['no_target'],
                            invalid=counts['invalid_proof'],nonconvergent=counts['nonconvergence'],
                            timeout=0,unsupported=0,answered=len(scores),below=len(scores)-hits,
                            accepted=hits,answer_rate=len(scores)/n,accept_rate=hits/n,
                            **distribution(rows,'score'),**distribution(rows,'confidence')))
        for t in CUTS:
            m = judge(judged,t)
            curves.append(dict(**key,threshold=t,positive_n=n,positive=sum(s>=t for s in scores),
                               abstention=1-len(scores)/n,hard_n=sum(r['kind']=='hard' for r in judged),
                               hard=sum(r['kind']=='hard' and r['score'] is not None and r['score']>=t
                                        for r in judged),**{'rank_'+k:v for k,v in m.items()}))
    write(dest/'decisions.csv',details)
    write(dest/'curves.csv',curves)


def accounting(root):
    dest = root/'followup/analysis'
    cells = load(root/'analysis/cells.csv')
    cfg = json.loads((root/'matrix.json').read_text())
    fp = digest((root/'matrix.json').read_bytes())
    props = set(json.loads((root/'plan/design.json').read_text())['properties'])
    totals = Counter()
    failures,profiles = [],Counter()
    for c,r in zip(cfg['cells'],cells,strict=True):
        if any(c[k]!=r[k] for k in ('stage','rep','setting','policy','arm')):
            raise ValueError('mismatched cells')
        cases = table(root,c['name'])
        field = 'selected' if c['rep']=='R1' else 'class_selected'
        invoked = sum(q[field] for q in cases)
        physical = len(c['indices'])
        reuse = invoked-physical
        if reuse:
            indices = set(c['indices'])
            same = sum(q[field] and i not in indices and not any(
                (v-1)%101295+1 in props for v in q['ids']) for i,q in enumerate(cases))
            if c['rep']!='filtered' or same!=reuse:
                raise ValueError('unexplained reuse')
        if invoked!=int(r['invoked']) or len(cases)!=int(r['n']):
            raise ValueError('denominator')
        totals.update(planned=len(cases),invoked=invoked,physical=physical,reused=reuse,
                      misses=len(cases)-invoked,unsupported=invoked if
                      (c['arm'],c['rep'])==('PLN','R2') else 0,
                      logical_nonconvergence=int(r['nonconvergence'] or 0))
    for key,c,ids in shards(cfg):
        path = root/f'extensions/{key}.gz'
        m = valid(path,fp,len(ids))
        if not m:
            raise ValueError(key)
        totals.update(shards=1,verified=m['n'],physical_nonconvergence=m['counts'].get('nonconvergence',0))
        if c['stage']!='paths' or c['arm'] not in ('Jeffreys','Plugin'):
            continue
        for row,i in zip(read_rows(path),ids,strict=True):
            case = table(root,c['name'])[i]
            n = len({v for scope in row['scopes'] for v in scope})
            edges = sum(len(scope)==2 for scope in row['scopes'])
            # Every path fixture starts at the conditioning node. Filtering can
            # disconnect fragments, so count components explicitly.
            labels = {v:v for scope in row['scopes'] for v in scope}
            for scope in row['scopes']:
                if len(scope)==2:
                    u,v = map(labels.get,scope)
                    if u!=v:
                        labels = {k:(u if z==v else z) for k,z in labels.items()}
            cycles = edges-n+len(set(labels.values()))
            failed = row['status']=='nonconvergence'
            profiles[c['arm'],case['kind'],cycles,failed] += 1
            if failed:
                failures.append(dict(shard=key,id=row['id'],arm=c['arm'],rep=c['rep'],
                        setting=c['setting'],kind=case['kind'],links=len(row['links']),nodes=n,
                        factors=len(row['scopes']),cycles=cycles,sweeps=row['raw'][1],
                        delta=row['raw'][2],last=row['score']))
    balance(totals['planned'],totals['physical'],totals['reused'],totals['misses'])
    if totals['physical']!=totals['verified'] or totals['physical_nonconvergence']!=len(failures):
        raise ValueError('physical counts')
    totals['process_failures'] = json.loads((root/'status.json').read_text())['errors']
    write(dest/'accounting.csv',[dict(totals)])
    write(dest/'limits.csv',failures)
    write(dest/'cycles.csv',[dict(arm=a,kind=k,cycles=c,failed=b,n=n)
                             for (a,k,c,b),n in profiles.items()])
