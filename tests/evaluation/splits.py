"""Inventory models and observations without instantiating inference engines."""
import csv
import gzip
import io
import json
import re
from collections import Counter
from decimal import Decimal
from functools import lru_cache
from hashlib import sha256
from math import prod
from pathlib import Path
from zipfile import ZipFile


@lru_cache(maxsize=65536)
def number(token):
    value=Decimal(token.decode('ascii'))
    if not value.is_finite() or value<0:
        raise ValueError('invalid potential')
    if not value:
        return b'0'
    _,digits,power=value.as_tuple()
    while digits[-1]==0:
        power+=1
        digits=digits[:-1]
    return bytes(d+48 for d in digits)+b'e'+str(power).encode()


def header(tokens):
    kind=next(tokens)
    if kind not in (b'MARKOV',b'BAYES'):
        raise ValueError('unknown model')
    n=int(next(tokens))
    cards=[int(next(tokens)) for _ in range(n)]
    count=int(next(tokens))
    if n<=0 or min(cards)<1 or count<0:
        raise ValueError('invalid dimensions')
    scopes=[]
    for _ in range(count):
        k=int(next(tokens))
        scope=tuple(int(next(tokens)) for _ in range(k))
        if len(set(scope))!=k or any(x<0 or x>=n for x in scope):
            raise ValueError('invalid scope')
        scopes.append(scope)
    return kind,cards,scopes


def uai(data, observations):
    tokens=iter(data.split())
    kind,cards,scopes=header(tokens)
    factors=[]
    for scope in scopes:
        size=int(next(tokens))
        if size!=prod(cards[x] for x in scope):
            raise ValueError('wrong table size')
        h=sha256(str(scope).encode())
        for _ in range(size):
            h.update(number(next(tokens))+b' ')
        factors.append(h.digest())
    if next(tokens,None) is not None:
        raise ValueError('trailing model data')
    model=sha256(kind+str(cards).encode()+b''.join(sorted(factors))).hexdigest()
    n,*obs=map(int,observations.split())
    pairs=sorted(zip(obs[::2],obs[1::2]))
    if len(obs)!=2*n or len(dict(pairs))!=n or any(
            not 0<=i<len(cards) or not 0<=v<cards[i] for i,v in pairs):
        raise ValueError('invalid evidence')
    return model,sha256(str(pairs).encode()).hexdigest()


def audit(rows):
    """Split priority is independent of archive traversal order."""
    seen={}
    models={}
    variants={}
    for row in rows:
        variants.setdefault(row['model'],set()).add(row.get('evidence'))
    priority={'development':0,'validation':1,'held-out':2}
    for r in sorted(rows,key=lambda r:(priority[r['split']],r['id'])):
        model=r['model']
        if 'evidence' in r:
            r['evidence_variants']=len(variants[model])
        key=(r['task'],model,r.get('evidence'))
        first=models.setdefault(model,r)
        if first['split']!=r['split']:
            r.update(status='leakage',source=first['id'])
        elif key in seen:
            r.update(status='duplicate',source=seen[key])
        else:
            r.update(status='include')
            seen[key]=r['id']


def occupancy(records):
    seen={}
    conflicts=set()
    duplicates=0
    sources={}
    for source,t,values in records:
        sources.setdefault(t,set()).add(source)
        if t in seen:
            if seen[t]!=values:
                conflicts.add(t)
            else:
                duplicates+=1
        seen[t]=values
    counts=Counter(t[:10] for t in seen if t not in conflicts)
    dates=sorted(counts)
    days={day:('development' if i<3*len(dates)//5 else
               'validation' if i<4*len(dates)//5 else 'held-out')
          for i,day in enumerate(dates)}
    if len(set(days.values()))!=3:
        raise ValueError('empty chronological partition')
    return dict(days=days,day_counts=dict(counts),duplicates=duplicates,
                conflicts=sorted(conflicts),cross_file=sorted(t for t in sources if len(sources[t])>1))


def inventory(records,cache):
    models=[]
    temporal={}
    for r in records:
        name=r['file']
        path=cache/name
        if r['format']=='occupancy':
            readings=[]
            official={}
            with ZipFile(path) as z:
                for member in ('datatraining.txt','datatest.txt','datatest2.txt'):
                    raw=z.read(member)
                    rows=csv.reader(io.StringIO(raw.decode()))
                    next(rows)
                    vals=[(member,row[1],tuple(row[2:])) for row in rows]
                    readings.extend(vals)
                    official[member]=dict(split='development' if member=='datatraining.txt'
                                          else 'held-out',rows=len(vals),sha256=sha256(raw).hexdigest())
            temporal=dict(file=name,official=official,chronological=occupancy(readings))
        elif r['format']=='uai':
            split='development' if name.startswith('Tuning') else 'held-out'
            with ZipFile(path) as z:
                for member in sorted(m for m in z.namelist() if m.endswith('.uai')):
                    model,ev=uai(z.read(member),z.read(member+'.evid'))
                    family=re.split(r'_\d|\.',Path(member).name,1)[0]
                    models.append(dict(id=name+'/'+member,file=name,member=member,
                                       task=r['task'],family=family,split=split,model=model,evidence=ev))
        elif r['format']=='bif':
            raw=gzip.decompress(path.read_bytes())
            model=sha256(b' '.join(raw.split())).hexdigest()
            split='development' if name.split('.')[0] in ('asia','alarm') else 'held-out'
            models.append(dict(id=name,file=name,task='BIF',model=model,split=split))
        else:
            models.append(dict(id=name,file=name,task='ProbLog',model=r['program_sha256'],
                               split='development'))
    audit(models)
    return dict(models=models,occupancy=temporal)


def write(folder,name,data):
    folder.mkdir(exist_ok=True,parents=True)
    (folder/name).write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')
