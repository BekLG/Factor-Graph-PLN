"""Small sense-specific IsA challenge. Missing links never imply falsehood."""
from math import comb
from statistics import mean
import json

from .budgets import batch, classify
from .conceptnet import split, read, index, retrieve, elapsed, perf_counter

# source, intended sense, positive(s), disjoint class, reachable sense error,
# unjudged candidate. Only the listed categories are adjudicated.
GOLD = [
    ('ostrich','living bird','bird','fish','grammatical_category','causal_agent'),
    ('bee','individual insect','insect','bird','gathering','very_strong'),
    ('salmon','living fish','fish','insect','color','food'),
    ('chicken','living bird','animal','fish','competition','food'),
    ('car','road automobile','vehicle','fish','chromatic_color','container'),
    ('rabbit','living mammal','animal','bird','contest','food'),
    ('plane','aircraft','machine','mammal','angular_unit','tool'),
    ('circle','geometric locus','shape','insect','ammunition','path'),
    ('tree','living woody plant','alive','vehicle','building_complex','poisonous'),
    ('sheep','farm animal','animal','fish','person','traveler'),
    ('butterfly','individual insect','insect','mammal','stroke','beautiful'),
    ('water','liquid H2O','fluid','bird','chromatic_color','food'),
]


def cases(facts, gold):
    held, _ = split(facts)
    hidden = {(x,y) for x,_,pos,*_ in gold for y in pos.split()}
    graph = index(facts,held | hidden)
    for x,sense,pos,neg,hard,unknown in gold:
        for kind,targets,label in [('positive',pos,1),('negative',neg,0),
                                   ('hard',hard,0),('unknown',unknown,None)]:
            for y in targets.split():
                start=perf_counter()
                edges=retrieve(graph,x,128)
                row=dict(x=x,sense=sense,y=y,kind=kind,label=label,
                         lookup_ms=elapsed(start),edges=[e[0] for e in edges])
                yield row, (x,y,edges) if any(e[3]==y for e in edges) else None


def rank(pairs):
    """Expected first-positive metrics under uniformly random tie breaking."""
    best=max((s for s,y in pairs if y),default=None)
    if best is None:
        return 0.,0.,0.
    offset=sum(s>best for s,_ in pairs)
    tied=[y for s,y in pairs if s==best]
    n,k=len(tied),sum(tied)
    out=[0.,0.,0.]
    for i in range(1,n-k+2):
        prob=comb(n-i,k-1)/comb(n,k)
        r=offset+i
        for j,v in enumerate((1/r,r<=1,r<=3)):
            out[j]+=prob*v
    return tuple(out)


def metrics(rows):
    valid=[r for r in rows if r['label'] is not None]
    answered=[r for r in valid if r['score'] is not None]
    pred=[r for r in answered if r['score']>=.5]
    tp=sum(r['label'] for r in pred)
    positives=sum(r['label'] for r in valid)
    groups=sorted({r['x'] for r in valid if r['label']})
    ranks=[rank([(round(r['score'],8),r['label']) for r in answered if r['x']==x]) for x in groups]
    return dict(precision=tp/len(pred) if pred else None,recall=tp/positives,
                f1=2*tp/(len(pred)+positives),coverage=len(answered)/len(valid),
                hard_fp=sum(r.get('kind')=='hard' for r in pred),
                **dict(zip(('mrr','hits1','hits3'),map(mean,zip(*ranks)))))


def evaluate(execute,path,folder):
    facts=list(read(path))
    held,goals=split(facts)
    pairs=list(cases(facts,GOLD))
    for r,j in pairs:
        q=r['x'],r['y']
        if r['kind']=='positive' and q not in goals:
            raise ValueError(q)
        if r['kind']=='hard' and (not j or q in held or any(
                e[2]==r['x'] and e[3]==r['y'] for e in j[2])):
            raise ValueError(q)
    batch(execute,[(r,j) for r,j in pairs if j])
    stats={}
    for arm in ('pln','bp'):
        scored=[]
        for r,j in pairs:
            status=classify(r,arm,r['lookup_ms']) if j else 'miss'
            r[arm+'_outcome']=status
            score=None
            if status in ('hit','below'):
                score=r['bp'] if arm=='bp' else r['pln'][0][1]
            scored.append(dict(r,score=score))
        stats[arm]=metrics(scored)
    folder.mkdir(exist_ok=True,parents=True)
    (folder/'ranking.json').write_text(json.dumps(dict(summary=stats,rows=[r for r,j in pairs]),indent=2)+'\n')
    print(stats)
