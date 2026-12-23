"""Explain the failed normalizations and export small solver-independent inputs."""
import json
from pathlib import Path
from shutil import copyfile

from ..controls.analysis import write
from ..controls.engines import prepare, wire
from ..controls.report import load
from ..controls.study import encode
from .numerical import key, grouped
from .reference import exact, enumerate_support, validate
from .solver import Host


def core(fs,goal):
    """Deletion-minimal inconsistent subset, with original factor indices."""
    names = validate(fs,goal)
    keep = list(range(len(fs)))
    for i in range(len(fs)):
        if not enumerate_support([fs[j] for j in keep if j!=i],names,goal)[0]:
            keep.remove(i)
    return keep


def contradictions(dest,models):
    rows = []
    with Host() as host:
        for uid,m in models.items():
            if m['exact_defined']:
                continue
            x,y = m['id'].split('/')[1:3]
            def compile_model(links,arm):
                q = wire(arm,prepare(x,y,links),0)
                return host.request(op='compile',mode=arm,kb=q['kb'])
            if m['setting']!='S0' or m['arm']!='Plugin' or '/flip' not in m['id']:
                raise ValueError('unexpected undefined model, inspect assumptions')
            fs = m['fs']
            indices = core(fs,m['goal'])
            links = m['links']
            clean = [[i,a,b,1.,c] for i,a,b,s,c in links]
            for (_,axes,t),(_,a,b,s,c) in zip(fs[1:],links,strict=True):
                if [v for v,n in axes]!=[m['names'][a],m['names'][b]] or t!=[[.98,.02],[1-s,s]]:
                    raise ValueError('factor order or strength')
            restored = exact(compile_model(clean,'Plugin'),m['goal'])
            alternative = exact(compile_model(links,'Jeffreys'),m['goal'])
            rows.append(dict(model=uid,id=m['id'],support=m['supported'],float_z=m['float_z'],
                             rational_z=m['rational_z'],core=indices,
                             premises=[links[i-1] for i in indices if i],
                             original=clean,restored_support=restored['supported'],
                             jeffreys_support=alternative['supported']))
    if rows:
        write(dest/'analysis/contradictions.csv',rows)


def evidence(root,rows):
    dest = root/'finalization'
    models = json.loads((dest/'results/models.json').read_text())
    population = load(dest/'analysis/population.csv')
    index = {key(r):r['model'] for r in population}
    contradictions(dest,models)
    selected = json.loads((dest/'results/selected.json').read_text())
    samples = {}
    for m in selected:
        if m['critical']:
            samples.setdefault('selected',[]).append((index[key(m)],m))
    solving = [r for r in rows if r['population']=='population']
    by_model = {(r['uid'],r['schedule']):r for r in solving}
    for r in load(dest/'analysis/selected.csv'):
        if r['limit']=='600' and r['rate']=='0.8':
            actual = by_model[index[key(r)],r['schedule']]
            if (r['state']!=actual['solver_status'] or
                    (float(r['score']) if r['score'] else None)!=actual['updated_score']):
                raise ValueError('selected replay differed from archive')
    for group in ('tree','cyclic'):
        choices = [m for m in models.values() if m['group']==group and
                   all(r['decision_valid'] and r['absolute_error']<1e-8
                       for r in solving if r['uid']==m['model'])]
        if choices:
            m = min(choices,key=lambda m:len(m['fs']))
            samples[group] = [(m['model'],m)]
    compact = []
    for name,pairs in samples.items():
        for uid,m in pairs:
            # Retain the original state space, query and factor semantics. A
            # detached constant multiplier is the only trivial removable factor.
            rec = {k:m[k] for k in ('shard','id','fs','links','goal','names','arm','rep','setting',
                   'cycles','supported','float_z','rational_z','exact_probability')}
            rec.update(group=name,uid=uid,evidence={'X0':1},
                       constants=[i for i,(_,_,t) in enumerate(m['fs'])
                                  if all(v==t[0] for v in t) and isinstance(t[0],(float,int))],
                       engine='b88d7ddcef5fb43c33ae265dff381c9137d42eb4')
            for r in solving:
                if r['uid']==uid:
                    rec[r['schedule']] = {k:r[k] for k in ('updated_score','solver_status','post_residual')}
            compact.append(rec)
    package = dest/'bp_fixtures'
    (package/'fixtures.json').write_text(encode(compact))
    for f in ('solver.py','reference.py','bp.pl','reproduce.py'):
        copyfile(Path(__file__).with_name(f),package/f)
    write(dest/'analysis/by_population.csv',grouped(
        [dict(r,group=models[r['uid']]['group']) for r in solving],['group','schedule','arm']))
    write(dest/'analysis/grid_summary.csv',grouped(
        [r for r in rows if r['population']=='grid'],['shard','schedule','initial']))
