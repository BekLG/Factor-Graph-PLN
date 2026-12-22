"""Paired cap-128 search and cost controls. Production sources stay unchanged."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
from pathlib import Path
import platform
import random
import re
import shutil
import sys
import threading
import time

import psutil
import run
from . import assurance, study
from .analysis import read_cell
from .design import assign, cn, digest, inputs, read_rows
from .diagnostics import replay, transaction
from .engines import Worker, prepare, validate, wire
from .pilot import ARMS

NATIVE = {f'q{q}-s{s}-{order}':(q,s,order) for q in (10,32,64,128)
          for s in (12,96) for order in ('original','reverse')}
MODES = list(NATIVE)+ARMS[1:]
BASE = next(iter(NATIVE))
RANDOM = [BASE,'q32-s12-original','q128-s96-original']
SEED = 1977


def witness(x,y,links):
    queue = deque([(x,[])])
    seen = {x}
    while queue:
        node,path = queue.popleft()
        for edge in links:
            if edge[1]!=node or edge[2] in seen:
                continue
            if edge[2]==y:
                return path+[edge]
            seen.add(edge[2])
            queue.append((edge[2],path+[edge]))
    return []


def traced_worker():
    """Instrument the pinned in-memory source only during single-threaded loading."""
    original = run.NATIVE
    try:
        for expr,marker in [('(BestCandidate PriorityRankNeg () $L)','(Prune $size)'),
                            ('       ($Tasks $Beliefs)\n','(Remaining (length $Tasks))')]:
            if run.NATIVE.count(expr)!=1:
                raise ValueError('unexpected native source')
            run.NATIVE = run.NATIVE.replace(expr,f'(progn (println! {marker}) {expr.strip()})\n')
        return Worker('PLN')
    finally:
        run.NATIVE = original


def machine():
    def read(path):
        return path.read_text().strip() if path.is_file() else None
    return dict(os=platform.platform(),python=sys.version,cores=psutil.cpu_count(),
                cpu=next((s.split(':')[-1].strip() for s in
                          (read(Path('/proc/cpuinfo')) or '').splitlines() if 'model name' in s),None),
                ram=psutil.virtual_memory().total,available=psutil.virtual_memory().available,
                governor=read(Path('/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor')),
                power={str(p.parent.name):read(p) for p in Path('/sys/class/power_supply').glob('*/online')},
                load=psutil.getloadavg())


def arm(mode):
    return 'PLN' if mode in NATIVE else mode


def ms(start):
    return (time.perf_counter()-start)*1000


class Experiment:
    def __init__(self,root):
        self.root = root
        self.dest = root/'followup'
        for folder in ('results','verification','analysis','logs','figures'):
            (self.dest/folder).mkdir(exist_ok=True,parents=True)
        start = time.perf_counter()
        self.cases = study.table(root,'cap128')
        self.records = {r['i']:r for r in read_rows(root/'plan/source.gz')}
        facts = list(cn.read(root/'inputs/conceptnet_background.metta'))
        load = ms(start)
        start = time.perf_counter()
        self.graph = cn.index(facts,cn.split(facts)[0])
        index = ms(start)
        self.s0 = assign('S0')
        self.links = [inputs(r,self.records,self.s0,False) for r in self.cases]
        self.ids = list(range(len(self.cases)))
        self.sample = sorted(self.ids,key=lambda i:(len(self.links[i]),i))[::12]
        path = root/'matrix.json'
        cfg = json.loads(path.read_text())
        if study.signature(root)!=cfg['pins']:
            raise ValueError('changed input or engine')
        ci,c = next((i,c) for i,c in enumerate(cfg['cells']) if
                    (c['name'],c['setting'],c['rep'],c['arm'])==('cap128','S0','R1','PLN'))
        self.ref = read_cell(root,digest(path.read_bytes()),ci,c)
        if len(self.ref)!=1200 or any(self.ref[i]['links']!=self.links[i] for i in self.ids):
            raise ValueError('baseline mismatch')
        self.fail = [i for i in self.ids if not self.ref[i]['valid']]
        pool = set(self.ids)-set(self.fail)
        self.match = []
        for i in sorted(self.fail,key=lambda i:-len(self.links[i])):
            j = min(pool,key=lambda j:(abs(len(self.links[i])-len(self.links[j])),
                                       self.cases[i]['multiple']!=self.cases[j]['multiple'],j))
            pool.remove(j)
            self.match.append(j)
        config = dict(pins=cfg['pins'],original=digest(path.read_bytes()),native=NATIVE,
                      sample=self.sample,failures=self.fail,controls=self.match,seed=SEED,
                      repeats=3,permutations=10,random=RANDOM,arms=MODES,
                      runner=digest(Path(__file__).read_bytes()))
        plan = self.dest/'matrix.json'
        encoded = study.encode(config)
        self.fp = digest(encoded.encode())
        if plan.exists():
            if plan.read_text()!=encoded:
                raise ValueError('changed follow-up configuration')
        else:
            study.atomic(self.dest/'manifest.json',study.encode(dict(
                run=f'followup-{time.time_ns()}',config=self.fp,started=time.time(),
                baseline=json.loads((root/'manifest.json').read_text())['run'],
                machine=machine(),load_ms=load,index_ms=index,pins=cfg['pins'])))
            study.atomic(plan,encoded)
        self.lock = threading.Lock()
        self.begin = time.time()
        self.done = self.reused = 0

    def status(self,name,state='RUNNING'):
        elapsed = time.time()-self.begin
        rate = (self.done-self.reused)/elapsed
        record = dict(state=state,phase=name,elapsed=elapsed,done=self.done,reused=self.reused,
                      calls_s=rate,heartbeat=time.time(),available=psutil.virtual_memory().available,
                      disk=shutil.disk_usage(self.dest).free,load=psutil.getloadavg())
        study.atomic(self.dest/'status.json',study.encode(record))
        print(name,self.done,round(rate,1),'calls/s',round(elapsed,1),'s',flush=True)

    def job(self,i,mode,variant='',beliefs=100):
        r = self.cases[i]
        q,s,order = NATIVE.get(mode,(10,12,'original'))
        links = self.links[i]
        j = prepare(r['x'],r['y'],links,tasks=q,steps=s,beliefs=beliefs)
        if variant=='oracle':
            j['links'] = witness(r['x'],r['y'],links)
        elif variant=='filter':
            j['links'] = inputs(r,self.records,self.s0,True)
        elif isinstance(variant,int):
            j['links'] = links.copy()
            random.Random(f'{SEED}/{i}/{variant}').shuffle(j['links'])
        elif order=='reverse':
            j['links'] = links[::-1]
        return j

    def timed(self,i,mode,w):
        r = self.cases[i]
        start = time.perf_counter()
        edges = cn.retrieve(self.graph,r['x'],128)
        lookup = ms(start)
        if [e[0] for e in edges]!=r['ids']:
            raise ValueError('retrieval mismatch')
        a = time.perf_counter()
        j = self.job(i,mode)
        request = wire(w.arm,j,0)
        adapt = ms(a)
        row, = transaction(w,[request])
        a = time.perf_counter()
        out = validate(w.arm,j,request,row)
        check = ms(a)
        out.update(total=ms(start),lookup=lookup,adapt=adapt,validation=check,
                   rss=max(w.base,w.peak),startup=w.load)
        return out

    def batches(self,name,mode,ids,w=None,variant='',beliefs=100,timed=False):
        results = []
        for off in range(0,len(ids),40):
            part = ids[off:off+40]
            key = f'{name}_{mode}_{off:04}'
            path = self.dest/f'results/{key}.gz'
            fp = digest(study.encode([self.fp,key,part,variant,beliefs,timed]).encode())
            fresh = False
            def compute():
                nonlocal fresh
                fresh = True
                start = time.perf_counter()
                if timed:
                    rows = [self.timed(i,mode,w) for i in part]
                else:
                    jobs = [self.job(i,mode,variant,beliefs) for i in part]
                    rows = w.run(jobs)
                    for j,row in zip(jobs,rows,strict=True):
                        trace = row['trace']
                        row.update(pruned=trace.count(f"(Prune {j['tasks']})"),
                                   evicted=trace.count(f'(Prune {beliefs})'),rss=w.stats['rss'],
                                   remaining=int(re.search(r'\(Remaining (\d+)\)',trace)[1]),
                                   evidence=[e[0] for e in j['links']])
                        if variant=='oracle':
                            expected = replay(j['x'],j['y'],j['links'],row['stamps'] or [])
                            if not row['valid'] or expected!=(row['score'],row['confidence']):
                                raise ValueError('oracle proof mismatch')
                wall = ms(start)
                for i,row in zip(part,rows,strict=True):
                    row.update(id=self.cases[i]['id'],i=i,batch_ms=wall/len(part))
                    if mode==BASE and variant=='' and beliefs==100 and row['raw']!=self.ref[i]['raw']:
                        raise ValueError('baseline drift')
                return rows
            rows = assurance.cached(path,fp,[self.cases[i]['id'] for i in part],compute if w else None)
            results.extend(rows)
            with self.lock:
                self.done += len(rows)
                self.reused += 0 if fresh else len(rows)
                if self.done%400<len(rows) or off+40>=len(ids):
                    self.status(key)
        return results

    def timing(self,pilot=False):
        with ExitStack() as stack:
            workers = {a:stack.enter_context(Worker(a)) for a in ARMS}
            for n in ([-1] if pilot else range(4)):
                modes = MODES[5*n:]+MODES[:5*n] if n>0 else MODES
                ids = self.ids if n==0 else self.sample[::3] if pilot else self.sample
                for mode in modes:
                    name = 'pilot' if pilot else f'time{n}'
                    self.batches(name,mode,ids,workers[arm(mode)],timed=True)

    def search(self,pilot=False):
        with ExitStack() as stack:
            workers = [stack.enter_context(traced_worker()) for _ in range(4)]
            pool = stack.enter_context(ThreadPoolExecutor(4))
            def series(slot):
                out = {}
                for mode in list(NATIVE)[slot::4]:
                    out[mode] = self.batches('probe' if pilot else 'search',mode,
                                            self.sample[::3] if pilot else self.ids,workers[slot])
                return out
            data = {k:v for block in pool.map(series,range(4)) for k,v in block.items()}
            if pilot:
                return
            idx = self.fail+self.match
            def random_orders(slot):
                for seed in range(slot,10,4):
                    for mode in RANDOM:
                        self.batches(f'perm{seed}',mode,idx,workers[slot],seed)
            list(pool.map(random_orders,range(4)))
            self.batches('oracle',BASE,self.fail,workers[0],'oracle')
            self.batches('filter',BASE,[i for i in self.ids if self.cases[i]['class_selected']],
                         workers[0],'filter')
            residual = sorted({r['i'] for k,rows in data.items() for r in rows
                               if r['evicted'] or (k.startswith('q128-s96') and not r['valid'])})
            study.atomic(self.dest/'residual.json',study.encode(residual))
            for b in (100,256,512):
                for mode in NATIVE:
                    self.batches('belief'+str(b),mode,residual,workers[0],beliefs=b)
