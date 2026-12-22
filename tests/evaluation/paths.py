"""Isolate reasoning on known support paths after simultaneous IsA masking."""
from random import Random
from itertools import chain, islice, groupby
from statistics import mean, median
import csv
import gzip
import json

from .conceptnet import read, split, index, DEADLINE
from .workloads import timed

MODES=('Plugin','Jeffreys')
KINDS=('clean','overlap','contradict','flip05','flip10','flip20','flip30')


def paths(graph,x,y,length,trail=()):
    if length==0:
        if x==y:
            yield trail
        return
    for b,e in graph.get(('IsA',x),{}).items():
        if b==x or any(t[2]==b for t in trail) or (b==y)!=(length==1):
            continue
        yield from paths(graph,b,y,length-1,trail+(e,))


def reports(edges,kind,seed):
    """Each record carries its original stable stamp. A conflict has a new ID."""
    rng=Random(seed)
    rate=int(kind[4:])/100 if kind.startswith('flip') else 0
    result=[(i,a,b,int(rng.random()>=rate),c) for i,_,a,b,c in edges]
    if kind=='overlap':
        result.append(result[-1])
    if kind=='contradict':
        i,a,b,_,c=result[-1]
        result.append((101295+i,a,b,0,c))
    return result


def compare(execute,inputs):
    exprs=[]
    goals=[]
    for links in inputs:
        names={links[0][1]:'X0'}
        sentences=['(Sentence (X0 (stv 1.0 1.0)) (0))']
        for i,x,y,s,c in links:
            names.setdefault(y,'X'+str(len(names)))
            sentences.append(f'(Sentence ((Implication {names[x]} {names[y]}) (stv {s}.0 {c})) ({i}))')
        kb='('+' '.join(sentences)+')'
        goals.append(names[links[-1][2]])
        for mode in MODES:
            exprs.append(f'(BP.run (STV.compile {kb} {mode}) 150 0.000000001 0.8)')
    outputs=iter(timed(execute,exprs,True))
    results=[]
    for target in goals:
        row={}
        for mode in MODES:
            t,result=next(outputs)
            row[mode]=next(p[1] for _,node,p in result[4] if node==target)
            row[mode+'_ms']=t
            row[mode+'_status']='timeout' if t>DEADLINE else result[1]
        results.append(row)
    return results


def design(facts):
    held,_=split(facts)
    graph=index(facts,held)
    for depth in (2,3,4,5,8):
        pool=[]
        for x,y in sorted(held):
            options=list(islice(paths(graph,x,y,depth),2))
            if len(options)==2:
                pool.append((x,y,options))
        for n,(x,y,options) in enumerate(Random(1977+depth).sample(pool,min(30,len(pool)))):
            for count in (1,2):
                edges=list(dict.fromkeys(chain.from_iterable(options[:count])))
                # Keep the first path's last edge last to perturb the same
                # conclusion in both conditions, even for a shared suffix.
                last=options[0][-1]
                edges.remove(last)
                edges.append(last)
                for kind in KINDS:
                    links=reports(edges,kind,1977+100*depth+n)
                    yield dict(x=x,y=y,depth=depth,paths=count,kind=kind,
                               shared=count*depth-len(edges),links=links)


def study(execute,path,folder):
    folder.mkdir(parents=True,exist_ok=True)
    cases=list(design(list(read(path))))
    for i in range(0,len(cases),20):
        jobs=cases[i:i+20]
        out=compare(execute,[j['links'] for j in jobs])
        for j,row in zip(jobs,out):
            j.update(row)
        if i%200==0:
            print(i,len(cases),flush=True)
    with gzip.open(folder/'paths.json.gz','wt') as f:
        json.dump(cases,f)
    summarize(cases,folder)


def decision(p):
    return 0 if abs(p-.5)<=1e-8 else (1 if p>.5 else -1)


def summarize(cases,folder):
    with (folder/'paths.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['depth','paths','kind','mode','n','answered','hits','ties','above_tie_band','mean_score','median_ms'])
        key=lambda r:(r['depth'],r['paths'],r['kind'])
        for cond,items in groupby(sorted(cases,key=key),key):
            group=list(items)
            for mode in MODES:
                p=[r[mode] for r in group if r[mode+'_status']=='Converged']
                writer.writerow([*cond,mode,len(group),len(p),sum(v>=.5 for v in p),
                                 sum(decision(v)==0 for v in p),sum(decision(v)>0 for v in p),
                                 mean(p) if p else '',median(r[mode+'_ms'] for r in group)])
