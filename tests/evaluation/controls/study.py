"""Frozen workload and per-shard durability for the ConceptNet controls."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import fcntl
from functools import lru_cache
import gzip
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import threading
import time

import psutil
import run
from .design import assign, digest, inputs, schedules, read_rows, dump
from .engines import Worker, prepare, validate, wire
from .pilot import ARMS, STAGES, check_design

HERE = Path(__file__).resolve().parent
CHUNK = 48


def atomic(path, content):
    tmp = path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(content)
    tmp.replace(path)


def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)


def event(root, **fields):
    with (root/'events.jsonl').open('a') as f:
        print(encode(dict(at=time.time(),**fields)),file=f)


def notify(root, state, detail):
    body = f"{json.loads((root/'manifest.json').read_text())['run']} {detail}"
    try:
        r = subprocess.run(['notify-send','--app-name=ConceptNet benchmark',state,body],
                           capture_output=True,text=True,timeout=10)
        event(root,notify=state,rc=r.returncode,error=r.stderr)
        return r.returncode==0
    except (OSError,subprocess.TimeoutExpired) as exc:
        event(root,notify=state,error=str(exc))
        return False


def signature(root):
    deps = Path(os.environ['ROMAN']).resolve()/'chainers'
    pins = {}
    for name, pin in [('roman','33cca3436747b94402a7f83f245c3aec43322ddf'),
                      ('roman-petta','3681b9baa28d005dfbad21ad9b5d46b243b1e323')]:
        repo = deps/name
        sha = subprocess.check_output(['git','-C',repo,'rev-parse','HEAD'],text=True).strip()
        if sha!=pin or subprocess.check_output(['git','-C',repo,'status','--porcelain','-uno']):
            raise ValueError('unexpected dependency '+name)
        pins[name] = sha
    pins['swi'] = subprocess.check_output(['swipl','--version'],text=True).strip()
    for f in [HERE/name for name in ('design.py','engines.py','worker.pl','pilot.py','study.py')]:
        pins[f.name] = digest(f.read_bytes())
    pins['native'] = digest(run.NATIVE.encode())
    pins['extension'] = digest(run.EXT.encode())
    if pins['native']!=run.PIN:
        raise ValueError('PLN pin')
    for f in sorted((root/'plan').iterdir()):
        pins['plan/'+f.name] = digest(f.read_bytes())
    for f in (root/'inputs').glob('conceptnet_background.*'):
        pins[f.name] = digest(f.read_bytes())
    pins['host'] = subprocess.check_output(['git','rev-parse','HEAD:vendor/PeTTa'],cwd=run.ROOT,text=True).strip()
    if subprocess.call(['git','diff','--quiet','HEAD','--','vendor/PeTTa'],cwd=run.ROOT):
        raise ValueError('modified host')
    return pins


@lru_cache(maxsize=100)
def table(root, name):
    return list(read_rows(root/'plan'/(name+'.gz')))


def create(root, workers):
    check_design(root/'plan',root/'reproduction')
    pilot = json.loads((root/'pilot/measure.json').read_text())
    scale = json.loads((root/f'pilot/scale{workers}.json').read_text())['rate']
    speedup = scale/json.loads((root/'pilot/scale1.json').read_text())['rate']
    prop = set(json.loads((root/'plan/design.json').read_text())['properties'])
    cells = []
    def add(stage,name,setting,rep,arm,policy,indices,attempts):
        measured = ('prefix101295' if stage.startswith('prefix') else
                    'cap128' if stage.startswith('cap') else stage)
        costs = [r for r in pilot if r['stage']==measured and r['arm']==arm and
                 r['rep']==('R2' if rep=='R2' else 'R1')]
        sec = sum(r['wall'] for r in costs)/sum(r['n'] for r in costs)
        cells.append(dict(stage=stage,name=name,setting=setting,rep=rep,arm=arm,policy=policy,
                          indices=indices,attempts=attempts,seconds=sec*len(indices)))
    for setting in schedules():
        focus = setting[0]!='S'
        for stage in (['cap128','ranking'] if focus else STAGES):
            names = [('focus' if focus else 'fixed',stage)]
            if setting.startswith(('S2','S3')) and stage not in ('edits','paths'):
                names.append(('rerank',stage+'-rank'+setting[-1]))
            for policy,name in names:
                rows = table(root,name)
                for rep in (['R1'] if focus else ['R1','filtered','R2']):
                    affected = [i for i,r in enumerate(rows) if rep!='filtered' or
                                any((k-1)%101295+1 in prop for k in r['ids'])]
                    sel = 'selected' if rep=='R1' else 'class_selected'
                    ids = [i for i in affected if rows[i][sel]]
                    for arm in ARMS:
                        add(stage,name,setting,rep,arm,policy,ids,len(affected))
    config = dict(pins=signature(root),workers=workers,chunk=CHUNK,threshold=.5,seed=1977,
                  budget=dict(steps=12,tasks=10,beliefs=100,expansions=12,sweeps=150),
                  cells=cells,speedup=speedup,
                  estimated_seconds=sum(c['seconds'] for c in cells)/speedup+50,
                  controls=dict(repeats=3,subset=100,native_steps=[12,24,48,96],
                                tasks=[10,32,128],updates=120,bootstrap=2000))
    path = root/'matrix.json'
    if path.exists():
        raise FileExistsError(path)
    atomic(path,encode(config))
    print('cells',len(cells),'attempts',sum(c['attempts'] for c in cells),
          'calls',sum(len(c['indices']) for c in cells),'seconds',config['estimated_seconds'])


def shards(config):
    for ci,c in enumerate(config['cells']):
        for offset in range(0,len(c['indices']),CHUNK):
            yield f'{ci:05}-{offset:04}', c, c['indices'][offset:offset+CHUNK]


def valid(path, fp, n):
    marker = path.with_suffix('.json')
    try:
        m = json.loads(marker.read_text())
        if (m['fingerprint']==fp and m['id']==path.stem and m['n']==n
                and m['sha']==digest(path.read_bytes())):
            return m
    except (OSError,ValueError,KeyError):
        pass
    return None


def materialize(root, records, c, ids):
    mapping = sidecar(c['setting'])
    samples = [table(root,c['name'])[i] for i in ids]
    jobs = [prepare(r['x'],r['y'],inputs(r,records,mapping,c['rep']!='R1'),c['rep']=='R2')
            for r in samples]
    return samples,jobs


sidecar = lru_cache(maxsize=6)(assign)


def execute(root, records, worker, item, fp):
    key,c,ids = item
    start = time.monotonic()
    trials,jobs = materialize(root,records,c,ids)
    answers = worker.run(jobs)
    counts = Counter()
    for j,r,out in zip(jobs,trials,answers,strict=True):
        out.update(id=r['id'],names=j['names'],links=j['links'])
        out['input'] = digest(encode([r['x'],r['y'],j['links']]).encode())
        counts[out['status']] += 1
        ms = out['solve_ms']+out['compile_ms']+r.get('lookup_ms',0)
        counts['over100ms'] += ms>100
        counts['accepted'] += out['status']=='answer' and out['score']>=.5
    dest = root/'extensions'/(key+'.gz')
    tmp = dest.with_suffix('.part')
    dump(tmp,answers)
    tmp.replace(dest)
    m = dict(id=key,fingerprint=fp,sha=digest(dest.read_bytes()),n=len(ids),counts=counts,
             stats=worker.stats,elapsed=time.monotonic()-start,last=trials[-1]['id'])
    atomic(dest.with_suffix('.json'),encode(m))
    return m


def check(root, replay=True):
    config = json.loads((root/'matrix.json').read_text())
    if signature(root)!=config['pins']:
        raise ValueError('engine, plan or code changed')
    fp = digest((root/'matrix.json').read_bytes())
    records = {r['i']:r for r in read_rows(root/'plan/source.gz')}
    missing,seen = [],0
    for key,c,ids in shards(config):
        path = root/'extensions'/(key+'.gz')
        if not valid(path,fp,len(ids)):
            missing.append(key)
            continue
        if replay:
            trials,jobs = materialize(root,records,c,ids)
            for n,(j,r,a) in enumerate(zip(jobs,trials,read_rows(path),strict=True)):
                if (r['id']!=a['id'] or a['links']!=j['links'] or j['names']!=a['names']
                        or a['input']!=digest(encode([r['x'],r['y'],j['links']]).encode())):
                    raise ValueError((key,n,'incorrect evidence'))
                if c['arm']=='Roman':
                    a['metrics'] = [['query-metric',k,v] for k,v in a['metrics'].items()]
                result = validate(c['arm'],j,wire(c['arm'],j,n),a.copy())
                for field in ['score','confidence','status','valid','stamps']:
                    if result[field]!=a[field]:
                        raise ValueError((key,n,field))
        seen += len(ids)
    print('verified calls',seen,'missing or invalid shards',len(missing),missing[:5],flush=True)
    return missing


def resume(root, stop_after=None):
    lock = (root/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    config = json.loads((root/'matrix.json').read_text())
    fp = digest((root/'matrix.json').read_bytes())
    if signature(root)!=config['pins']:
        raise ValueError('engine, plan or code changed')
    meta = json.loads((root/'manifest.json').read_text())
    (root/'extensions').mkdir(exist_ok=True)
    pause = root/'pause'
    pause.unlink(missing_ok=True)
    for sig in (signal.SIGTERM,signal.SIGINT):
        signal.signal(sig,lambda *_:pause.touch())
    start = time.time()
    counts, by_stage, totals, provisional = Counter(),Counter(),Counter(),defaultdict(Counter)
    pending, live, workers = [], {}, []
    done_seconds = 0
    state = dict(run=meta['run'],pins=meta['pins'],start=meta['started'],phase='matrix',
                 state='RUNNING',errors=0,retries=0,timeouts=0,peak=0,last_error=None,
                 resume=f'python3 tests/conceptnet_study.py resume {root}')
    def account(item,m):
        nonlocal done_seconds
        key,c,ids = item
        by_stage[c['stage']] += m['n']
        counts.update(m['counts'])
        done_seconds += c['seconds']*m['n']/len(c['indices'])
        state.update(checkpoint=key,last=m['last'])
        if c['policy']=='fixed' and c['setting']=='S0' and c['stage']=='cap128':
            counter = provisional[c['arm']+'-'+c['rep']]
            counter['n'] += m['n']
            counter['accepted'] += m['counts']['accepted']
    for item in shards(config):
        key,c,ids = item
        totals[c['stage']] += len(ids)
        m = valid(root/'extensions'/(key+'.gz'),fp,len(ids))
        if m:
            account(item,m)
        else:
            pending.append(item)
    base,prior = sum(by_stage.values()),done_seconds
    cost = sum(c['seconds'] for c in config['cells'])
    planned = sum(totals.values())
    skips = sum(c['attempts'] for c in config['cells'])-planned
    proc = psutil.Process()
    def snapshot():
        now = time.time()
        rss = 0
        cpu = 0
        for p in [proc]+proc.children(recursive=True):
            try:
                rss += p.memory_info().rss
                cpu += p.cpu_times().user
            except psutil.Error:
                pass
        finished = sum(by_stage.values())
        elapsed = max(.001,now-start)
        rem = max(0,cost-done_seconds)
        speed = (done_seconds-prior)/elapsed if elapsed>90 and done_seconds>prior else config['speedup']
        eta = rem/speed
        state.update(heartbeat=now,elapsed_s=now-meta['started'],session_s=elapsed,
                     planned=planned,finished=finished,remaining=planned-finished,
                     retrieval_skips=skips,counts=counts,throughput=(finished-base)/elapsed,
                     eta_minutes=[round(.85*eta/60,1),round(1.35*eta/60,1)],
                     rss_sum_mib=round(rss/2**20),peak=max(state['peak'],round(rss/2**20)),
                     cpu_seconds_live=round(cpu,2),free_gib=round(shutil.disk_usage(root).free/2**30,1),
                     available_gib=round(psutil.virtual_memory().available/2**30,1),
                     stages={k:[by_stage[k],n] for k,n in totals.items()},active=list(live.values()),
                     provisional_cap128=provisional,warning='Incomplete until audited. Counts use score >= 0.5.')
        atomic(root/'status.json',json.dumps(state,indent=2)+'\n')
        atomic(root/'status.md',f"# {state['run']} · {state['state']}\n\n{finished:,} / {planned:,} calls. "
               f"Estimated minutes remaining {state['eta_minutes']}.\n\n```json\n{json.dumps(state,indent=2)}\n```\n")
    snapshot()
    event(root,phase='resume',pending=len(pending),fingerprint=fp)
    records = {r['i']:r for r in read_rows(root/'plan/source.gz')}
    local = threading.local()
    def do(item):
        pool = local.__dict__.setdefault('workers',{})
        arm = item[1]['arm']
        if arm not in pool:
            pool[arm] = Worker(arm)
            workers.append(pool[arm])
        return execute(root,records,pool[arm],item,fp)
    limit = config['workers']
    if stop_after:
        pending = pending[:stop_after]
        limit = 1
    futures = {}
    cursor = 0
    try:
        with ThreadPoolExecutor(limit) as pool:
            while cursor<len(pending) or futures:
                if state['free_gib']<5 or state['available_gib']<1:
                    pause.touch()
                    state['last_error'] = 'resource pressure'
                while not pause.exists() and cursor<len(pending) and len(futures)<limit:
                    item = pending[cursor]
                    cursor += 1
                    key,c,ids = item
                    live[key] = dict(shard=key,started=time.time(),**{k:c[k] for k in
                                    ['arm','rep','stage','setting','policy']})
                    event(root,dispatch=key)
                    futures[pool.submit(do,item)] = item
                if not futures:
                    break
                ready,_ = wait(futures,timeout=15,return_when=FIRST_COMPLETED)
                for future in ready:
                    item = futures.pop(future)
                    key,c,ids = item
                    del live[key]
                    try:
                        m = future.result()
                    except Exception as exc:
                        state['errors'] += 1
                        state['timeouts'] += isinstance(exc,TimeoutError)
                        state['last_error'] = [key,str(exc)]
                        event(root,failed=key,error=str(exc))
                        if state['errors']>=3:
                            pause.touch()
                    else:
                        account(item,m)
                        event(root,complete=key,n=m['n'],seconds=m['elapsed'])
                snapshot()
        state['state'] = ('ERROR' if state['errors'] else
                          'PAUSED' if sum(by_stage.values())<planned else 'MATRIX_FINISHED')
        snapshot()
        event(root,state=state['state'],calls=sum(by_stage.values()))
    finally:
        for w in workers:
            w.close()
        lock.close()
    return state['state']


def status(root,watch=False):
    while True:
        s = json.loads((root/'status.json').read_text())
        print(json.dumps(s,indent=2),flush=True)
        if not watch or s['state']!='RUNNING':
            break
        time.sleep(15)
