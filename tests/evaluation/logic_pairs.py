"""Frozen development requests shared by vanilla PLN and PeTTa factor inference."""
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import json
from time import perf_counter

from .catalog import ROOT
from .matched import controls, expression, validate_controls
from .splits import write
from .translation import translate
from .workloads import timed, DEADLINE_MS


def coverage():
    rows = json.loads((ROOT/'benchmarks/splits.json').read_text())['models']
    public = {}
    for task in ('BIF','MAR','PR','ProbLog'):
        inputs = [r['id'] for r in rows if r['task']==task and r['split']=='development'
                  and r['status']=='include']
        # No public input ships with explicitly authored native premises.
        public[task] = dict(translate(task,None),inputs=inputs,count=len(inputs))
    return dict(public=public, derived_rings=dict(count=150,**translate('ProbLog',None)))


def sequence():
    fixtures = list(controls())
    for rep,indices in enumerate(((0,0,1,0),(0,0,2,0),(3,3),(4,4))):
        key = f'1977|logic|{fixtures[indices[0]][1].source}|{rep}|paired'
        seed = int.from_bytes(sha256(key.encode()).digest()[:8],'big')
        for phase,i in zip(('fresh','warm','add','retract'),indices):
            yield rep,seed,phase,fixtures[i]


def pairs(execute, budget=DEADLINE_MS):
    rows = []
    for rep,seed,phase,(task,model,ps) in sequence():
        rows.append(dict(sequence=rep, seed=seed, phase=phase, task=task, source=model.source,
                         evidence=model.evidence, budget_ms=budget,
                         premises=[asdict(p) for p in ps]))
    for arm,graph in (('vanilla',False),('graph',True)):
        requests = []
        for row,(_,_,_,(task,model,ps)) in zip(rows,sequence()):
            start = perf_counter()
            mapping = translate(task,model,ps)
            translated = perf_counter()
            requests.append(expression(model,ps,mapping,graph))
            ready = perf_counter()
            row['target'] = mapping['target']
            row[arm] = dict(translation_ms=(translated-start)*1000,
                            preparation_ms=(ready-translated)*1000)
        for row,(duration,answer) in zip(rows,timed(execute,requests,graph)):
            stats = row[arm]
            elapsed = duration+stats['translation_ms']+stats['preparation_ms']
            status = 'ok'
            if elapsed>budget:
                status = 'timeout'
            elif graph and (not answer or answer[0]!='Exact'):
                status = 'inference-failure'
            elif not answer:
                status = 'abstention'
            value = (answer[3][2][1] if graph else answer[0][1]) if status=='ok' else None
            stats.update(answer=answer,strength=value,query_ms=duration,status=status)
    return rows


def summarize(rows):
    return {arm:dict(Counter(r[arm]['status'] for r in rows)) for arm in ('vanilla','graph')}


def collect(execute, output):
    report = coverage()
    report.update(controls=validate_controls(execute),paired=pairs(execute))
    report['counts'] = summarize(report['paired'])
    write(output,'logic-pairs.json',report)
