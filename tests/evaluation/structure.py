"""Structural diagnostics on scopes only. No fitting, conditioning or scoring."""
from collections import Counter
from heapq import heapify, heappop, heappush
from itertools import combinations
import gzip
import re
from zipfile import ZipFile

from .splits import header


def bif(text):
    variables=re.findall(r'variable\s+(\S+)\s*\{\s*type\s+discrete\s*\[\s*(\d+)',text)
    ids={name:i for i,(name,_) in enumerate(variables)}
    scopes=[]
    for body in re.findall(r'probability\s*\(([^)]*)\)',text):
        names=re.findall(r'[^\s,|]+',body)
        if not names or any(name not in ids for name in names):
            raise ValueError('missing or unknown BIF variable')
        scopes.append(tuple(ids[name] for name in names))
    if (not ids or len(ids)!=len(variables) or len(scopes)!=len(ids)
            or len({s[0] for s in scopes})!=len(ids)):
        raise ValueError('expected one declaration and CPT per variable')
    return [int(c) for _,c in variables], scopes


def components(adj):
    unseen=set(adj)
    sizes=[]
    while unseen:
        queue=[unseen.pop()]
        size=0
        while queue:
            x=queue.pop()
            size+=1
            for y in adj[x]:
                if y in unseen:
                    unseen.remove(y)
                    queue.append(y)
        sizes.append(size)
    return sizes


def width(adj, budget=2000000):
    """Destructive min-degree elimination. Bound residual components if capped."""
    heap=[(len(v),x) for x,v in adj.items()]
    heapify(heap)
    peak=0
    while adj:
        degree,x=heappop(heap)
        if x not in adj or len(adj[x])!=degree:
            continue
        budget-=degree*(degree-1)//2
        if budget<0:
            return max(peak,max(components(adj))-1),True
        peak=max(peak,degree)
        neighbors=adj.pop(x)
        for y in neighbors:
            adj[y].remove(x)
            adj[y].update(neighbors)
            adj[y].remove(y)
            heappush(heap,(len(adj[y]),y))
    return peak,False


def profile(cards,scopes):
    n=len(cards)
    if not n or min(cards)<1:
        raise ValueError('invalid domains')
    adj={i:set() for i in range(n)}
    for scope in scopes:
        if len(set(scope))!=len(scope) or any(i not in adj for i in scope):
            raise ValueError('invalid factor')
        for i,j in combinations(scope,2):
            adj[i].add(j)
            adj[j].add(i)
    edges=sum(map(len,adj.values()))//2
    groups=len(components(adj))
    upper,capped=width(adj)
    return dict(variables=n, factors=len(scopes), cardinalities=dict(Counter(cards)),
                arities=dict(Counter(map(len,scopes))), components=groups,
                edges=edges, density=2*edges/(n*(n-1)) if n>1 else 0.,
                primal_cycles=edges-n+groups,
                factor_cycles=sum(max(0,len(s)-1) for s in scopes)-n+groups,
                width_upper=upper, width_capped=capped)


def profiles(cache,manifest):
    results={}
    by_hash={}
    for row in manifest['models']:
        if row['task']=='ProbLog':
            continue
        key=row['model']
        if key not in by_hash:
            file=cache/row['file']
            if row['task']=='BIF':
                cards,scopes=bif(gzip.decompress(file.read_bytes()).decode())
            else:
                with ZipFile(file) as z:
                    _,cards,scopes=header(iter(z.read(row['member']).split()))
            by_hash[key]=profile(cards,scopes)
        results[row['id']]=by_hash[key]
    return results
