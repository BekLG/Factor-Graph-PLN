"""Paired interventions. Each pair changes just one setting."""
from collections import defaultdict
import csv
from random import Random
from statistics import mean

from .cases import CAP, cells, designs, make, seeds
from .methods import RATE, numerical, oracle
from .metrics import paired, read, write


def contrasts(cfg, seed):
    variants = [('plain',False,1.,False), ('sync',False,RATE,False),
                ('priority',True,RATE,False), ('reuse',True,RATE,True)]
    Random(seed).shuffle(variants)
    result = {(r['method'],r['phase']): r for r in numerical(cfg,seed,'all',variants)}
    truth = {phase:oracle(make(cfg,seed,phase=='update'))['p'] for phase in ('cold','update')}
    rows = []
    for name,left,right,phase in [('damping','plain','sync','cold'),
                                  ('scheduling','sync','priority','cold'),
                                  ('cache','priority','reuse','update')]:
        row = dict(case=cfg['name'],seed=seed,intervention=name,phase=phase)
        for label,method in [('left',left),('right',right)]:
            r = result[method,phase]
            for key in ('ms','updates','reads','status','p'):
                row[label+'_'+key] = r[key]
            row[label+'_mae'] = mean(abs(p-q) for p,q in zip(r['p'],truth[phase]))
        for k in ('ms','mae'):
            row['delta_'+k] = row['right_'+k]-row['left_'+k]
        rows.append(row)
    return rows


def report(folder):
    results = []
    groups = defaultdict(list)
    for cfg in designs():
        if cells(make(cfg,1)['fs'])>CAP:
            break
        for seed in seeds():
            for row in contrasts(cfg,seed):
                results.append(row)
                groups[row['case'],row['intervention']].append(row)
        print(cfg['name'],len(results),flush=True)
    write(folder/'ablation.jsonl.gz',results)
    episodes = read(folder/'episodes.jsonl.gz')
    for row in episodes:
        key = ('independent' if row['independent'] else 'shared') + str(row['delay'])
        groups[key,'temporal' if not row['temporal'] else 'sharing' if not row['sharing']
               else 'full'].append(row)
    with (folder/'ablation.csv').open('w',newline='') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow(('case','enabled','metric','off_mean','on_mean','difference','lo','hi'))
        for (name,flag),rows in sorted(groups.items()):
            if flag=='full':
                continue
            if flag in ('temporal','sharing'):
                left,right = rows,groups[name,'full']
                keys = ('brier','nll','variance','noise','squared_parameter_error')
            else:
                keys = ('ms','mae','updates','reads')
                left,right = [[dict(seed=r['seed'],**{k:r[label+'_'+k] for k in keys})
                              for r in rows] for label in ('left','right')]
            for k in keys:
                writer.writerow((name,flag,k,mean(r[k] for r in left),mean(r[k] for r in right),
                                 *paired(right,left,k)))
