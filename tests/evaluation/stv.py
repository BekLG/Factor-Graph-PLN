"""STV accuracy and calibration on simulated evidence. See STV_EVALUATION.md.

The seeds, counts, pipelines and rules were fixed before the data.
G2: for VE.run and for BP.run, the paired 95% CI of MAE_old - MAE_new over
families bench4 to dup is above 0, and no family has a CI below 0.
G3: STV.interval (z = 1.96) on STV.beliefs Jeffreys covers the truth in 0.85
to 0.99 of the (problem, variable) pairs, with mean logit z^2 in 0.5 to 2.0."""
import csv
from itertools import product
from math import isfinite, log, sqrt
from random import Random
import re
from statistics import mean, median
import subprocess

from reference import parse
from .metrics import write

SHAPES = {'bench4': ('chain','diamond','ring','two_loops'), 'chain': ('chain6','chain10'),
          'dag': ('dag8','dag12'), 'loopy': ('loopy8','loopy12'),
          'dup': ('chain6','diamond','dag8'), 'nosource': ('dag8','chain6')}
FAMILIES = ('bench4','chain','dag','loopy','dup')  # nosource is a report-only group
COUNTS = dict(bench4=20, chain=40, dag=40, loopy=40, dup=27, nosource=20)  # per shape and regime
REGIMES, MIXED = ('small','mixed','large'), (1,2,5,10,20,50,200)
BENCH4 = dict(chain='AB BC', diamond='AB AC BD CD', ring='AB BC CA', two_loops='AB BC CA BD DA')
BASE, BOOT, Z = 100000, 2000, 1.96
BP_ARGS = '150 0.000000001 0.8'  # as tests/benchmark.py; PLN.Query also gets its 12 steps
BATCH = dict(old=20, new=20, pln=20, conf=5)
NAMES = dict(old=('oldVE','oldBP'), new=('newVE','newBP','plugVE','plugBP'), pln=('pln',), conf=('conf',))
VE, BP = ('oldVE','newVE','plugVE'), ('oldBP','newBP','plugBP')


def reach(arcs, a, b):
    seen, todo = {a}, [a]
    while todo:
        x = todo.pop()
        for u,v in arcs:
            if u == x and v not in seen:
                if v == b:
                    return True
                seen.add(v)
                todo.append(v)
    return False


def parents(rng, xs, i, choices):
    return [(xs[p],xs[i]) for p in sorted(rng.sample(range(i),min(i,rng.choice(choices))))]


def structure(rng, family, shape):
    if family == 'bench4' or shape == 'diamond':
        arcs = [tuple(x) for x in BENCH4[shape].split()]
        return sorted({x for a in arcs for x in a}), arcs
    n = int(re.sub(r'\D','',shape))
    xs = ['A'] + [f'X{i:02d}' for i in range(1,n)]
    if shape.startswith('chain'):
        return xs, list(zip(xs,xs[1:]))
    if shape.startswith('dag'):
        return xs, [a for i in range(1,n) for a in parents(rng,xs,i,(1,2))]
    while True:
        # A DAG base, then back arcs j -> i that close a directed cycle: about 1.5 n arcs, at least one back arc.
        arcs = [a for i in range(1,n) for a in parents(rng,xs,i,(1,1,2))]
        back = 0
        while len(arcs) < round(1.5*n) or back == 0:
            cands = [(xs[j],xs[i]) for i in range(1,n) for j in range(i+1,n)
                     if (xs[j],xs[i]) not in arcs and (xs[i],xs[j]) not in arcs
                     and reach(arcs,xs[i],xs[j])]
            if not cands:
                break
            arcs.append(rng.choice(cands))
            back += 1
        if back:
            return xs, arcs


def trials(rng, theta, regime):
    n = (rng.randint(1,5) if regime == 'small' else rng.choice(MIXED) if regime == 'mixed'
         else rng.randint(50,200))
    return [1 if rng.random() < theta else 0 for _ in range(n)]


def split(rng, xs):
    m = min(rng.choice((2,3)),len(xs))
    cuts = [0] + sorted(rng.sample(range(1,len(xs)),m-1)) + [len(xs)]
    return [xs[a:b] for a,b in zip(cuts,cuts[1:])]


def exact(nodes, sources, arcs):
    """P(X = 1) of the product model by enumeration. None without support."""
    idx = {x:i for i,x in enumerate(nodes)}
    total, hits = 0., [0.]*len(nodes)
    for bits in product((0,1),repeat=len(nodes)):
        w = 1.
        for x,t in sources:
            w *= t if bits[idx[x]] else 1-t
        for a,b,t in arcs:
            q = t if bits[idx[a]] else .02
            w *= q if bits[idx[b]] else 1-q
        total += w
        for i,bit in enumerate(bits):
            if bit:
                hits[i] += w
    return [h/total if total else None for h in hits]


def cells():
    return [(f,s,g) for f in SHAPES for s in SHAPES[f] for g in REGIMES for _ in range(COUNTS[f])]


def make(pid, family, shape, regime):
    rng = Random(BASE+pid)
    nodes, arcs = structure(rng,family,shape)
    into = {b for _,b in arcs}
    # tests/benchmark.py gives A a source also when A has an incoming arc.
    theta = {x:rng.uniform(.05,.95) for x in nodes if x not in into or x == 'A'}
    arcs = [(a,b,rng.uniform(.05,.95)) for a,b in arcs]
    sentences = []
    def add(term, xs):
        n, k = len(xs), sum(xs)
        sentences.append(dict(term=term,n=n,k=k,s=k/n,c=n/(n+1),id=len(sentences)+1))
    for x,t in theta.items():
        xs = trials(rng,t,regime)
        if family != 'nosource' or x != 'A':  # nosource draws the trials of A and drops them
            add(x,xs)
    for a,b,t in arcs:
        xs = trials(rng,t,regime)
        for part in split(rng,xs) if family == 'dup' else [xs]:
            add((a,b),part)
    return dict(pid=pid,family=family,shape=shape,regime=regime,nodes=nodes,sources=theta,
                arcs=arcs,sentences=sentences,truth=exact(nodes,list(theta.items()),arcs))


def num(x):
    s = repr(float(x))
    return s if 'e' not in s else f'{float(x):.20f}'.rstrip('0')


def term(t):
    return t if isinstance(t,str) else f'(Implication {t[0]} {t[1]})'


def kb(p):
    return '(' + ' '.join(f'(Sentence ({term(x["term"])} (stv {num(x["s"])} {num(x["c"])})) ({x["id"]}))'
                          for x in p['sentences']) + ')'


def factors(p):
    """The main mapping: one factor per sentence with t = s. It does not use c."""
    fs = []
    for x in p['sentences']:
        row, t = f'({num(1-x["s"])} {num(x["s"])})', x['term']
        fs.append(f'(Factor (({t} 2)) {row})' if isinstance(t,str) else
                  f'(Factor (({t[0]} 2) ({t[1]} 2)) ((0.98 0.02) {row}))')
    return '(' + ' '.join(fs) + ')'


def lines(group, p):
    xs, k = '(' + ' '.join(p['nodes']) + ')', kb(p)
    if group == 'old':
        fs = factors(p)
        exprs = [f'(map-atom {xs} $x (collapse (VE.run {fs} $x () ())))', f'(BP.run {fs} {BP_ARGS})']
    elif group == 'new':
        exprs = [e for mode in ('Jeffreys','Plugin') for e in (
            f'(let $fs (STV.compile {k} {mode}) (map-atom {xs} $x (collapse (VE.run $fs $x () ()))))',
            f'(BP.run (STV.compile {k} {mode}) {BP_ARGS})')]
    elif group == 'pln':
        exprs = [f'(map-atom {xs} $x (collapse (PLN.Query {k} $x 12)))']
    else:
        exprs = [f'(let $b (STV.beliefs {k} {xs} Jeffreys) ($b (map-atom $b $y (STV.interval $y {Z}))))']
    return [f'!(println! (let* (($t0 (current-time)) ($v (collapse {e})) ($t1 (current-time))) '
            f'(R {p["pid"]} {name} (- $t1 $t0) $v)))' for name,e in zip(NAMES[group],exprs)]


def solve(execute, probs, log=lambda *args: None):
    """{pid: {name: (seconds, value)}}. A failed batch runs again one problem at a time."""
    got, count = {}, dict(processes=0,failures=0)
    def batch(group, part):
        count['processes'] += 1
        try:
            out = execute('stv_'+group,'\n'.join(x for p in part for x in lines(group,p)),True)
        except (RuntimeError,subprocess.TimeoutExpired):
            out = ''
        rows = {}
        for s in out.splitlines():
            if s.startswith('(R '):
                _,pid,name,secs,value = parse(s)
                rows[int(pid),name] = secs,value
        if any((p['pid'],n) not in rows for p in part for n in NAMES[group]):
            count['failures'] += 1
            if len(part) > 1:
                for p in part:
                    rows.update(batch(group,[p]))
        return rows
    for group,size in BATCH.items():
        for i in range(0,len(probs),size):
            for (pid,name),row in batch(group,probs[i:i+size]).items():
                got.setdefault(pid,{})[name] = row
        log('stv',group,len(probs),'problems')
    return got, count


def answers(name, value, nodes):
    """p for each node (None if missing) and a status."""
    p = [None]*len(nodes)
    if value is None or not value:
        return p, 'no row' if value is None else 'empty'
    v = value[0]
    if name in VE:
        bad = None
        for i,r in enumerate(v):
            if r and isinstance(r[0],list) and r[0][0] == 'Exact':
                p[i] = r[0][3][2][1]
            else:
                bad = bad or (r[0] if r else 'empty')
        return p, bad
    if name in BP:
        at = {b[1]:b[2][1] for b in v[4]}
        return [at.get(x) for x in nodes], v[1]
    if name == 'pln':
        return [r[0][0][1] if r and r[0] and r[0][0][0] == 'stv' else None for r in v], None
    at = {b[1]:[b[2][1],b[2][2],i[2],i[3]] for b,i in zip(*v)}  # [p, c, lo, hi]
    return [at.get(x) for x in nodes], None


def record(p, got):
    r = {k:p[k] for k in ('pid','family','shape','regime','nodes','truth')}
    for name in NAMES['old']+NAMES['new']+('pln','conf'):
        secs,value = got.get(p['pid'],{}).get(name,(None,None))
        r[name],status = answers(name,value,p['nodes'])
        r[name+'_s'] = secs
        if name in VE+BP:
            r[name+'_status'] = status
        if name in BP and value:
            r[name+'_sweeps'] = value[0][2]
    return r


def mae(r, name, fill=None):
    errs = []
    for p,t in zip(r[name],r['truth']):
        if p is None:
            if fill is None:
                return None
            p = fill
        errs.append(abs(p-t))
    return mean(errs)


def boot(xs):
    """Mean and percentile 95% CI over a bootstrap of problems."""
    if not xs:
        return None, None, None
    rng, n = Random(0), len(xs)
    ms = sorted(sum(xs[rng.randrange(n)] for _ in range(n))/n for _ in range(BOOT))
    return mean(xs), ms[int(0.025*BOOT)], ms[int(0.975*BOOT)-1]


def gain(rs, a, b):
    """MAE_a - MAE_b on complete cases, and with a missing p scored as 0.5."""
    both = [r for r in rs if mae(r,a) is not None and mae(r,b) is not None]
    return dict(n=len(both),problems=len(rs),
                mae_a=mean(mae(r,a) for r in both) if both else None,
                mae_b=mean(mae(r,b) for r in both) if both else None,
                gain=boot([mae(r,a)-mae(r,b) for r in both]),
                gain_fill=boot([mae(r,a,.5)-mae(r,b,.5) for r in rs]),
                missing_a=sum(mae(r,a) is None for r in rs),missing_b=sum(mae(r,b) is None for r in rs))


def groups(recs):
    main = [r for r in recs if r['family'] in FAMILIES]
    return ([('overall',main)] + [(f,[r for r in recs if r['family'] == f]) for f in FAMILIES]
            + [('regime '+g,[r for r in main if r['regime'] == g]) for g in REGIMES]
            + [(f+' '+g,[r for r in recs if r['family'] == f and r['regime'] == g])
               for f in FAMILIES for g in REGIMES])


def zval(b, t):
    p,c = b[0],b[1]
    if c >= 1:
        return 0. if p == t else float('inf')
    if p <= 0 or p >= 1:
        return float('inf')
    return (log(p/(1-p))-log(t/(1-t)))/sqrt((1-c)/(p*(1-p)))


def calib(rs, only=None):
    """Pooled coverage and mean z^2. The bootstrap moves all pairs of a problem together."""
    per, missing, infinite = [], 0, 0
    for r in rs:
        h = n = 0
        z2 = 0.
        for x,b,t in zip(r['nodes'],r['conf'],r['truth']):
            if only and x != only:
                continue
            if b is None:
                missing += 1
                continue
            h += 1 if b[2] <= t <= b[3] else 0
            z = zval(b,t)
            infinite += not isfinite(z)
            z2 += z*z
            n += 1
        if n:
            per.append((h,z2,n))
    if not per:
        return dict(pairs=0,missing=missing)
    def pooled(sample):
        n = sum(s[2] for s in sample)
        return sum(s[0] for s in sample)/n, sum(s[1] for s in sample)/n
    cov, z2 = pooled(per)
    rng, bc, bz = Random(0), [], []
    for _ in range(BOOT):
        c1,z1 = pooled([per[rng.randrange(len(per))] for _ in per])
        bc.append(c1)
        bz.append(z1)
    bc.sort()
    bz.sort()
    lo, hi, pairs = int(0.025*BOOT), int(0.975*BOOT)-1, sum(s[2] for s in per)
    return dict(pairs=pairs,problems=len(per),missing=missing,coverage=(cov,bc[lo],bc[hi]),
                z2=(z2,bz[lo],bz[hi]),coverage_missing_as_miss=sum(s[0] for s in per)/(pairs+missing),
                infinite_z=infinite)


def flat(table, group, result):
    return [(table,group,k,*(v if isinstance(v,tuple) else (v,None,None))) for k,v in result.items()]


def analyse(recs):
    """Rows (table, group, metric, value, lo, hi) of summary.csv."""
    nos = [r for r in recs if r['family'] == 'nosource']
    nos_groups = [('nosource',nos)] + [('nosource '+g,[r for r in nos if r['regime'] == g]) for g in REGIMES]
    out, rules = [], {}
    for solver,(old,new,plug) in (('VE',VE),('BP',BP)):
        for table,a,b,parts in ((solver+' old-new',old,new,groups(recs)),
                                (solver+' old-plugin',old,plug,groups(recs)[:9]),
                                (solver+' plugin-new',plug,new,groups(recs)[:9]),
                                (solver+' nosource',old,new,nos_groups)):
            t = {label:gain(rs,a,b) for label,rs in parts}
            out += [row for label,res in t.items() for row in flat(table,label,res)]
            if table.endswith('old-new'):
                rules['G2 '+solver] = bool(t['overall']['gain'][1] is not None and t['overall']['gain'][1] > 0
                                           and all(t[f]['gain'][2] is None or t[f]['gain'][2] >= 0 for f in FAMILIES))
    for label,rs in groups(recs)[:9]:
        pairs = [(r,i) for r in rs for i,p in enumerate(r['pln'])
                 if p is not None and r['oldVE'][i] is not None and r['newVE'][i] is not None]
        res = dict(answered=len(pairs),variables=sum(len(r['nodes']) for r in rs))
        for name in ('pln','oldVE','newVE'):
            res['mae_'+name] = mean(abs(r[name][i]-r['truth'][i]) for r,i in pairs) if pairs else None
        for name in ('pln','oldVE','newVE'):
            res['fill_'+name] = mean(mae(r,name,.5) for r in rs) if rs else None
        out += flat('PLN.Query',label,res)
    cal = {label:calib(rs) for label,rs in groups(recs)}
    out += [row for label,res in cal.items() for row in flat('calibration',label,res)]
    out += flat('calibration nosource','all variables',calib(nos)) + flat('calibration nosource','root A only',calib(nos,'A'))
    c = cal['overall']
    rules['G2'] = rules['G2 VE'] and rules['G2 BP']
    rules['G3'] = bool(c.get('pairs') and .85 <= c['coverage'][0] <= .99 and .5 <= c['z2'][0] <= 2)
    for name in VE+BP+('conf','pln'):
        secs = [r[name+'_s'] for r in recs if r[name+'_s'] is not None]
        res = dict(rows=len(secs),total_s=sum(secs),median_s=median(secs) if secs else None,
                   max_s=max(secs,default=None),problems_missing=sum(None in r[name] for r in recs),
                   variables_missing=sum(r[name].count(None) for r in recs))
        if name in BP:
            res['limit_hits'] = sum(r[name+'_status'] == 'Limit' for r in recs)
            res['median_sweeps'] = median([r[name+'_sweeps'] for r in recs if r.get(name+'_sweeps')] or [0])
        out += flat('pipelines',name,res)
        out += [('seconds by family',name,f,sum(r[name+'_s'] or 0 for r in recs if r['family'] == f),None,None)
                for f in SHAPES]
    return [('rules',k,'pass',int(v),None,None) for k,v in rules.items()] + out


def mirror(p, mode):
    """Exact marginals of one pipeline in Python: a check of the MeTTa code, not a result."""
    if mode == 'old':
        terms = [(x['term'],x['s']) for x in p['sentences']]
    else:
        pool = {}
        for x in p['sentences']:
            n,k = pool.get(x['term'],(0,0))
            pool[x['term']] = n+x['n'],k+x['k']
        terms = [(key,k/n if mode == 'Plugin' else n/(n+1)*(k/n)+(1-n/(n+1))*.5)
                 for key,(n,k) in pool.items()]
    return exact(p['nodes'],[(x,t) for x,t in terms if isinstance(x,str)],
                 [(*x,t) for x,t in terms if not isinstance(x,str)])


def checks(probs, recs):
    gap = dict(oldVE=0.,newVE=0.,plugVE=0.,conf_vs_newVE=0.)
    for p,r in zip(probs,recs):
        for name,mode in (('oldVE','old'),('newVE','Jeffreys'),('plugVE','Plugin')):
            for a,b in zip(r[name],mirror(p,mode)):
                if a is not None and b is not None:
                    gap[name] = max(gap[name],abs(a-b))
        for a,b in zip(r['conf'],r['newVE']):
            if a is not None and b is not None:
                gap['conf_vs_newVE'] = max(gap['conf_vs_newVE'],abs(a[0]-b))
    return gap


def collect(execute, folder):
    folder.mkdir(parents=True,exist_ok=True)
    probs = [make(pid,*cell) for pid,cell in enumerate(cells())]
    got, count = solve(execute,probs,lambda *args: print(*args,flush=True))
    recs = [record(p,got) for p in probs]
    write(folder/'raw.jsonl.gz',recs)
    rows = (analyse(recs) + flat('processes','PeTTa',count)
            + [('checks',k,'max_abs_difference',v,None,None) for k,v in checks(probs,recs).items()])
    with (folder/'summary.csv').open('w',newline='') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow(('table','group','metric','value','lo','hi'))
        writer.writerows(rows)
    for row in rows[:4]:
        print(*row[:4],flush=True)
