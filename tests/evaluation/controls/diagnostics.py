"""Search controls, paired timing, simple proof replay and live update probes."""
from collections import Counter
from contextlib import ExitStack
import gzip
import json
from pathlib import Path
import time

from fgscale.residual import Residual
from ..changes import solve, transplant
from .design import assign, dump, inputs, read_rows, schedules
from .engines import Worker, prepare, wire
from .pilot import ARMS


def replay(x, y, links, stamps):
    """Replay a single MP chain only. Branching revisions require a proof tree."""
    if len(set(stamps))!=len(stamps) or 0 not in stamps:
        return None
    pending = set(stamps)-{0}
    tv = (1.,1.)
    while pending:
        choices = {i:(b,s,c) for i,a,b,s,c in links if i in pending and a==x}
        if len(choices)!=1:
            return None
        i,(x,s,c) = choices.popitem()
        pending.remove(i)
        a,k = tv
        tv = (a*s+.02*(1-a),a*s*k*c)
    return tv if x==y else None


def residual_edits(x,y,states):
    result = []
    for n,links in enumerate(states):
        model = {0:['Factor',[[x,2]],[0.,1.]],-1:['Factor',[[y,2]],[1.,1.]]}
        for i,a,b,s,c in links:
            t = c*s+(1-c)*.5
            model[i] = ['Factor',[[a,2],[b,2]],[[.98,.02],[1-t,t]]]
        row = {}
        vectors = []
        for mode in (['warm','cold'] if n%2 else ['cold','warm']):
            start = time.monotonic()
            if mode=='warm':
                cache = transplant(cache,previous,model) if n else Residual(list(model.values()))
                graph = cache
            else:
                graph = Residual(list(model.values()))
            state,writes,v = solve(graph)
            row[mode+'_ms'] = (time.monotonic()-start)*1000
            row[mode+'_writes'] = writes
            row[mode+'_state'] = state
            row[mode] = v[y]
            vectors.append(v)
        previous = model
        a,b = vectors
        if a.keys()!=b.keys():
            raise ValueError('domain mismatch')
        row['error'] = max(abs(a[k]-b[k]) for k in a)
        result.append(row)
    return result


def search(root):
    records = {r['i']:r for r in read_rows(root/'plan/source.gz')}
    sources = []
    for stage,filename in [('prefix101295','conceptnet/101295'),('cap64','budgets/64')]:
        old = json.load(gzip.open(root/'reproduction'/(filename+'.json.gz')))
        old = old['rows'] if isinstance(old,dict) else old
        for r,b in zip(read_rows(root/f'plan/{stage}.gz'),old,strict=True):
            if b.get('pln')==[]:
                sources.append(r)
    if len(sources)!=31:
        raise ValueError(len(sources))
    results = []
    with Worker('PLN') as worker:
        s0 = assign('S0')
        for order in ('original','reverse','support-only'):
            for steps,tasks in [(12,10),(24,10),(48,10),(96,10),(12,32),(12,128),(96,32),(96,128)]:
                jobs = []
                for r in sources:
                    x,y = r['x'],r['y']
                    links = inputs(r,records,s0,False)
                    if order=='reverse':
                        links.reverse()
                    if order=='support-only':
                        mids = {b for _,a,b,*_ in links if a==x} & {a for _,a,b,*_ in links if b==y}
                        links = [e for e in links if (e[1]==x and e[2] in mids) or
                                 (e[1] in mids and e[2]==y)]
                    jobs.append(prepare(x,y,links,steps=steps,tasks=tasks))
                rows = worker.run(jobs)
                results.extend(dict(row,id=r['id'],order=order,job=j)
                               for row,r,j in zip(rows,sources,jobs,strict=True))
                print(order,steps,tasks,sum(r['valid'] is True for r in rows),
                      'cloud',rows[0]['raw'],flush=True)
    dump(root/'analysis/search.gz',results)


def paired(root):
    """One live process at a time for measurements. Repeat the same IDs."""
    records = {r['i']:r for r in read_rows(root/'plan/source.gz')}
    sample = set(json.loads((root/'plan/design.json').read_text())['pilot'])
    s0 = assign('S0')
    with ExitStack() as stack:
        workers = {arm:stack.enter_context(Worker(arm)) for arm in ARMS}
        for n in range(3):
            for arm in ARMS[n:]+ARMS[:n]:
                w = workers[arm]
                for stage in ['prefix101295','cap128']:
                    rows = [r for r in read_rows(root/f'plan/{stage}.gz')
                            if r['pair'] in sample and r['selected']]
                    jobs = [prepare(r['x'],r['y'],inputs(r,records,s0,False)) for r in rows]
                    trials = []
                    for start in range(0,len(jobs),40):
                        results = w.run(jobs[start:start+40])
                        trials.extend(dict(v,id=r['id'],batch=w.stats,order=n)
                                      for v,r in zip(results,rows[start:]))
                    original = list(read_rows(root/f'pilot/{arm}-S0-R1-{stage}.gz'))
                    for a,b in zip(trials,original,strict=True):
                        if a['id']!=b['id'] or a['raw']!=b['raw']:
                            raise ValueError((arm,stage,a,b))
                    dump(root/f'analysis/repeat-{n}-{arm}-{stage}.gz',trials)
                    print('repeat',n,arm,stage,len(trials),flush=True)


def residual(root):
    records = {r['i']:r for r in read_rows(root/'plan/source.gz')}
    rows = list(read_rows(root/'plan/edits.gz'))
    for key in schedules()[:16]:
        mapping = assign(key)
        for clean in (False,True):
            results = []
            for start in range(0,len(rows),6):
                group = rows[start:start+6]
                states = [inputs(r,records,mapping,clean) for r in group]
                out = residual_edits(group[0]['x'],group[0]['y'],states)
                results.extend(dict(a,id=r['id'],links=links) for a,r,links in zip(out,group,states))
            dump(root/f'analysis/residual-{key}-{int(clean)}.gz',results)
            print(key,clean,len(results),max(a['error'] for a in results),flush=True)


def transaction(worker, requests):
    path = worker.home/'edit'
    path.write_text(''.join(json.dumps(r)+'\n' for r in requests))
    print(path,file=worker.proc.stdin,flush=True)
    worker.read('done exited(0)')
    return list(map(json.loads,(worker.home/'edit.out').read_text().splitlines()))


def withdrawal(worker):
    """The named rule control permits inversion. Never pool its scores with R1."""
    j = prepare('a','c',[[1,'a','b',1.,.9],[2,'b','c',1.,.9]])
    probes = {}
    for key,identity in [('named','e2'),('wrapped',['no_inverse','e2']),('base','e2')]:
        q = wire('Roman',j,0)
        if key=='named':
            q['kb'][-1][1] = identity
        # A failed nonempty-withdrawal check emits no middle row. The last
        # query is independent of that check and observes any surviving proof.
        probes[key] = transaction(worker,[q,dict(q,kb=[['withdraw',identity]]),dict(q,kb=[])])
    return probes


def live(worker, groups):
    """Maintain the same KB for insert/grow. Invalidate it for destructive edits."""
    requests = []
    for n,jobs in enumerate(groups):
        names = {jobs[0]['x']:'X0'}
        for job in jobs:
            for x in job['names']:
                names.setdefault(x,'X'+str(len(names)))
        for i,j in enumerate(jobs):
            key = 6*n + (i-1 if i in (1,4) else i)
            q = wire('Roman',dict(j,names=names),key)
            kb = q['kb']
            if i in (1,4):
                if kb[:len(last)]!=last:
                    raise ValueError('not an insertion')
                q['kb'] = kb[len(last):]
            requests.append(q)
            last = kb
    answers = transaction(worker,requests)
    for q,a in zip(requests,answers,strict=True):
        if len(q['kb'])!=len(a['loaded']) or any(v[2]!=q['goal'] for v in a['raw']):
            raise ValueError('update mismatch')
    return answers


def updates(root, slot=0, workers=1):
    records = {r['i']:r for r in read_rows(root/'plan/source.gz')}
    rows = list(read_rows(root/'plan/edits.gz'))
    with Worker('Roman') as worker:
        if slot==0:
            (root/'analysis/withdrawal.json').write_text(json.dumps(withdrawal(worker),indent=2))
        for key in schedules()[:16][slot::workers]:
            mapping = assign(key)
            for rep in ('R1','filtered','R2'):
                output = root/f'analysis/live-{key}-{rep}.gz'
                results = []
                for start in range(0,len(rows),36):
                    batch = rows[start:start+36]
                    jobs = [prepare(r['x'],r['y'],inputs(r,records,mapping,rep!='R1'),rep=='R2')
                            for r in batch]
                    responses = live(worker,[jobs[i:i+6] for i in range(0,len(jobs),6)])
                    for r,a in zip(batch,responses,strict=True):
                        results.append(dict(a,id=r['id'],incremental=r['op'] in ('insert','grow')))
                dump(output,results)
                print(key,rep,len(results),flush=True)


def inheritance():
    """Isolated modeling control. Uniform marginals never enter the main arm."""
    import subprocess
    import run
    from reference import parse
    host = run.ROOT/'vendor/PeTTa/src/metta.pl'
    kb = ('((Sentence ((Inheritance X0 X1) (stv 1.0 0.9)) (1)) '
          '(Sentence ((Inheritance X1 X2) (stv 1.0 0.9)) (2)))')
    query = f'(PLN.Query {kb} (Inheritance X0 X2) 12 10 100)'
    code = f"""
!(println! (Check missing {query}))
!(println! (Check guard (SyllogisticRuleGuard Inheritance)))
!(println! (Check impossible (Truth_Deduction (stv 0.9 0) (stv 0.1 0)
    (stv 0.1 0) (stv 1.0 0.9) (stv 1.0 0.9))))
!(println! (Check raw (STV.compile {kb} Jeffreys)))
(= (STV $term) (stv 0.5 0))
!(println! (Check prior {query}))
"""
    out = subprocess.run(['swipl','-q','-s',host,'-g',
        "assertz(working_dir('.')),read_string(user_input,_,S),process_metta_string(S,_),halt",
        '--','-s'],text=True,capture_output=True,check=True,input=run.NATIVE+'\n'+run.EXT+code)
    rows = {k:v for _,k,v in (parse(line) for line in out.stdout.splitlines()
                               if line.startswith('(Check '))}
    rows['raw_scope'] = rows['raw'][0][1]
    return rows
