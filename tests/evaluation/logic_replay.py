"""Replay controlled native proof witnesses separately from graph timing."""
from collections import Counter
from hashlib import sha256

from audit import render
from .native_controls import native_run
from .splits import write
from .workloads import timed


def witnesses(record):
    """Recover a witness from primitive stamps and selected intermediate sentences."""
    if not record['answer']:
        return
    stamp = record['canonical_stamp']
    premises = {p['stamp']:p for p in record['premises'] if p['stamp'] in stamp}
    terms = {}
    for i,p in premises.items():
        args = p['terms']
        term = args[0] if len(args)==1 else ['Implication',*args]
        terms[(i,)] = [term,['stv',p['strength'],p['confidence']]]
    for _,statement,ids in record['agenda']:
        if len(ids)>1:
            terms[tuple(ids)] = statement
    goal = [record['goal'],record['answer'][0]]
    if terms.get(tuple(stamp)) != goal:
        raise ValueError('winning proof absent from selected control agenda')

    def visit(ids):
        if len(ids)==1:
            return
        result = terms[ids]
        for left,a in terms.items():
            if not set(left)<set(ids):
                continue
            right = tuple(i for i in ids if i not in left)
            if right not in terms:
                continue
            b = terms[right]
            if a[0]==b[0]==result[0]:
                rule = 'Revision'
            elif b[0]==['Implication',a[0],result[0]]:
                rule = 'MP'
            else:
                continue
            yield from visit(left)
            yield from visit(right)
            yield dict(rule=rule,parents=[left,right],stamp=ids,statement=result), (
                f'(collapse (|- {render(a)} {render(b)}))')
            return
        raise ValueError(f'no disjoint native witness for {ids}')
    yield from visit(tuple(stamp))


def arm(execute, extended):
    records = native_run(execute,extended)
    jobs = []
    for record in records.values():
        record['steps'] = []
        for step,expr in witnesses(record):
            record['steps'].append(step)
            jobs.append((step,expr))
    if jobs:
        outputs = timed(execute,[expr for _,expr in jobs],extended)
        for (step,_),(_,answers) in zip(jobs,outputs):
            if step['statement'] not in answers:
                raise ValueError(f'native rule replay failed: {step}')
    return records


def differences(left,right):
    out = []
    a,b = left['answer'],right['answer']
    if bool(a)!=bool(b):
        out.append('availability')
    if a and b:
        if a[0]!=b[0]:
            out.append('arithmetic')
        if sorted(set(a[1]))!=sorted(set(b[1])):
            out.append('stamp')
        elif a[1]!=b[1]:
            out.append('stamp-order')
    for key in ('goal','premises','retrieved','budgets','status','steps','agenda'):
        if left[key]!=right[key]:
            out.append(key)
    return out


def replay(execute):
    off, on = arm(execute,False), arm(execute,True)
    diffs = {k:differences(v,on[k]) for k,v in off.items()}
    paired = [k for k in off if off[k]['answer'] and on[k]['answer']]
    counts = {name:dict(Counter(v['status'] for v in records.values()))
              for name,records in [('off',off),('on',on)]}
    return dict(off=off,on=on,counts=counts,differences=diffs,paired=len(paired),
                matched=sum(not diffs[k] for k in paired))


def collect(execute, output, home, pin, extension):
    report = replay(execute)
    digest = sha256()
    for root in ('src','lib','run.sh'):
        path = home/root
        for f in sorted(path.rglob('*')) if path.is_dir() else [path]:
            if f.is_file():
                digest.update(str(f.relative_to(home)).encode()+b'\0'+sha256(f.read_bytes()).digest())
    report.update(petta_sha256=digest.hexdigest(),pln_sha256=pin,
                  extension_sha256=sha256(extension.encode()).hexdigest())
    write(output,'logic-replay.json',report)
    if any(report['differences'].values()):
        raise ValueError('native replay divergence, see logic-replay.json')
