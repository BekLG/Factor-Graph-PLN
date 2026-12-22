"""Incremental residual BP on ConceptNet neighborhoods with changing evidence."""
import csv
import gzip
import json
from random import Random
from statistics import median
from time import perf_counter

from fgscale.residual import Residual
from .conceptnet import read, split, index, retrieve


def transplant(old, previous, current):
    """Rebuild adjacency, then seed only identical factors by stable ID and axis."""
    graph=Residual(list(current.values()))
    saved={(key,x):old.messages[e] for key,group in zip(previous,old.groups)
           for e in group for _,x in [old.edges[e]]}
    for key,group in zip(current,graph.groups):
        if current[key]==previous.get(key):
            for e in group:
                graph.messages[e]=saved[key,graph.edges[e][1]][:]
    graph._prepare()
    return graph


def factor(edge):
    _,_,a,b,c=edge
    p=(1+c)/2
    return ['Factor',[[a,2],[b,2]],[[.98,.02],[1-p,p]]]


def solve(graph):
    _,status,writes,_,beliefs=graph.run(150*len(graph.edges),1e-9,.8,8)
    return status,writes,{x:v[1] for _,x,v in beliefs}


def sequence(x,y,edges,extra,order):
    model={0:['Factor',[[x,2]],[0.,1.]]}
    model.update({e[0]:factor(e) for e in edges})
    model[-1]=['Factor',[[y,2]],[1.,1.]]
    cache=Residual(list(model.values()))
    if solve(cache)[0]!='Converged':
        raise ValueError('initial solve failed')
    for i,(op,table) in enumerate([('add',[.1,.9]),('revise',[.9,.1]),
                                   ('retract',[1.,1.]),('grow',None),('shrink',None)]):
        edited=model.copy()
        if table:
            edited[-1]=['Factor',[[y,2]],table]
        elif op=='grow':
            edited[extra[0]]=factor(extra)
        else:
            del edited[extra[0]]
        row=dict(x=x,y=y,operation=op,extra=extra[0],edges=[e[0] for e in edges])
        answers={}
        for arm in (('warm','cold') if (order+i)%2 else ('cold','warm')):
            start=perf_counter()
            if arm=='cold':
                graph=Residual(list(edited.values()))
            else:
                if table:
                    cache.replace(len(model)-1,table)
                else:
                    cache=transplant(cache,model,edited)
                graph=cache
            status,writes,values=solve(graph)
            row[arm+'_ms']=(perf_counter()-start)*1000
            row[arm+'_status']=status
            row[arm+'_writes']=writes
            row[arm+'_p']=values[y]
            answers[arm]=values
        if answers['warm'].keys()!=answers['cold'].keys():
            raise ValueError('different domains')
        row['nodes']=len(values)
        row['max_difference']=max(abs(v-answers['cold'][key]) for key,v in answers['warm'].items())
        yield row
        model=edited


def changes(path,folder):
    facts=list(read(path))
    held,goals=split(facts)
    graph=index(facts,held)
    rng=Random(1977)
    trials=[]
    for cap in (8,16,32,64):
        pool=[]
        for x,y in sorted(goals):
            edges=retrieve(graph,x,cap)
            nodes={x}|{e[3] for e in edges}
            if y not in nodes:
                continue
            extra=next((e for e in graph.get(('IsA',y),{}).values() if e[3] not in nodes),None)
            if extra:
                pool.append((x,y,edges,extra))
        for i,job in enumerate(rng.sample(pool,30)):
            trials.extend(dict(r,cap=cap) for r in sequence(*job,i))
    folder.mkdir(parents=True,exist_ok=True)
    with gzip.open(folder/'changes.json.gz','wt') as f:
        json.dump(trials,f)
    with (folder/'changes.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        cols=['cold_ms','warm_ms','cold_writes','warm_writes']
        writer.writerow(['cap','operation','n','converged',*cols,'max_difference'])
        for cap,op in sorted({(r['cap'],r['operation']) for r in trials}):
            rows=[r for r in trials if (r['cap'],r['operation'])==(cap,op)]
            ok=sum(r['cold_status']==r['warm_status']=='Converged' for r in rows)
            writer.writerow([cap,op,len(rows),ok,*[median(r[c] for r in rows) for c in cols],
                             max(r['max_difference'] for r in rows)])
