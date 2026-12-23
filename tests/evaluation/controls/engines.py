"""Isolated batches on the two pinned MeTTa hosts, with verified answer types."""
import json
import os
from pathlib import Path
import re
import select
import subprocess
import tempfile
from time import monotonic

import psutil
import run
from .design import admit


def prepare(x, y, links, typed=False, steps=12, tasks=10, beliefs=100, debug=False):
    names = {x: 'X0'}
    observed = {}
    for i, a, b, s, c in links:
        if not isinstance(i, int) or i <= 0 or not (0 <= s <= 1 and 0 <= c <= 1):
            raise ValueError('invalid evidence')
        if observed.setdefault(i, (a,b,s,c)) != (a,b,s,c):
            raise ValueError('conflicting identity')
        for n in (a,b):
            names.setdefault(n, 'X'+str(len(names)))
    names.setdefault(y, 'X'+str(len(names)))
    return dict(links=links, names=names, x=x, y=y, typed=typed, steps=steps,
                tasks=tasks, beliefs=beliefs, debug=debug)


def wire(arm, j, n):
    names, typed = j['names'], j['typed']
    goal = names[j['y']]
    if arm == 'Roman':
        kb = ['base','closure'] if typed else [[':', 'e0', ['Prop','X0'], ['STV',1.,1.]]]
        for i, a, b, s, c in j['links']:
            tv = ['STV',s,c]
            if typed:
                kb.append([':', f'e{i}', ['ClassEdge',names[a],names[b]], tv])
            else:
                kb.append([':', ['no_inverse',f'e{i}'],
                           ['Implication',['Prop',names[a]],['Prop',names[b]]],
                           ['CTV',tv,['STV',.02,1.]]])
        goal = ['Under','X0',goal] if typed else ['Prop',goal]
    else:
        inheritance = typed and arm == 'PLN'
        rel = 'Inheritance' if inheritance else 'Implication'
        kb = [] if inheritance else [['Sentence', ['X0',['stv',1.,1.]], [0]]]
        for i, a, b, s, c in j['links']:
            kb.append(['Sentence', [[rel,names[a],names[b]],['stv',s,c]], [i]])
        if inheritance:
            goal = [rel,'X0',goal]
    return dict(name=f'kb{n}', kb=kb, goal=goal,
                **{k:j[k] for k in ('steps','tasks','beliefs','debug')})


def validate(arm, j, request, r):
    raw = r['raw']
    score = conf = valid = stamps = None
    if arm in ('Plugin','Jeffreys'):
        state, iters, residual, score = raw
        expected = {(j['names'][a], j['names'][b]) for _,a,b,*_ in j['links']}
        if {tuple(x) for x in r['scopes'] if len(x)>1} != expected:
            raise ValueError('compiler dropped an arc')
        status = ('no_target' if score is None else
                  'answer' if state == 'Converged' else 'nonconvergence')
    else:
        status = 'no_proof'
        if arm == 'PLN':
            if request['goal'] != r['goal']:
                raise ValueError('wrong goal')
            r['selections'] = r['trace'].count('(SELECTED ')
            if raw:
                (_, score, conf), stamps = raw
        else:
            if len(r['loaded']) != len(request['kb']):
                raise ValueError('incomplete knowledge base')
            r['metrics'] = {key:value for _,key,value in r['metrics']}
            if raw:
                _, proof, target, (tag,score,conf) = raw[0]
                if target != request['goal'] or tag != 'STV':
                    raise ValueError('wrong Roman answer')
                stamps = list(map(int, re.findall(r"'e(\d+)'", repr(proof))))
        if raw:
            evidence = [e for e in j['links'] if e[0] in stamps]
            ids = set(stamps)
            # A certain conditioning assertion may occur in each branch.
            # Repeated observations are flagged even for a returned revision.
            r['disjoint'] = len(ids - {0}) == sum(i != 0 for i in stamps)
            valid = ((0 in ids) != j['typed']
                     and ids - {0} == {e[0] for e in evidence}
                     and admit(j['x'], j['y'], evidence))
            status = 'answer' if valid else 'invalid_proof'
    if any(v is not None and not 0 <= v <= 1 for v in (score,conf)):
        raise ValueError('invalid truth value')
    return dict(r, score=score, confidence=conf, valid=valid, stamps=stamps, status=status)


class Worker:
    def __init__(self, arm):
        self.arm = arm
        self.tmp = tempfile.TemporaryDirectory(prefix='cn-worker-')
        self.home = Path(self.tmp.name)
        self.log = (self.home/'errors').open('w')
        if arm == 'Roman':
            deps = Path(os.environ['ROMAN']).resolve()/'chainers'
            host = deps/'roman-petta'
            source = deps/'roman/pettachainer/metta/petta_chainer.metta'
        else:
            host = run.ROOT/'vendor/PeTTa'
            source = self.home/'runtime.txt'
            source.write_text(run.NATIVE + ('\n'+run.EXT if arm != 'PLN' else ''))
        cmd = ['swipl','-q','--stack-limit=2g','-s',str(Path(__file__).with_name('worker.pl')),
               '-g','start','-t','halt','--',str(host/'src/metta.pl'),arm,str(source),'-s']
        start = monotonic()
        self.proc = subprocess.Popen(cmd, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=self.log, cwd=self.home, start_new_session=True,
                                     env=dict(os.environ,PETTA_LOAD_CACHE=self.tmp.name))
        self.watch = psutil.Process(self.proc.pid)
        try:
            self.read('ready')
        except Exception:
            self.close()
            raise
        self.load = monotonic()-start
        self.base = self.watch.memory_info().rss

    def read(self, expected):
        start = monotonic()
        self.peak = 0
        while monotonic()-start < 300:
            try:
                for p in [self.watch] + self.watch.children():
                    self.peak = max(self.peak,p.memory_info().rss)
            except psutil.Error:
                pass
            if select.select([self.proc.stdout],[],[],.05)[0]:
                line = self.proc.stdout.readline().strip()
                if line == expected:
                    return
                if not line or line.startswith('done '):
                    raise RuntimeError(line + (self.home/'errors').read_text()[-1800:])
        raise TimeoutError(self.arm)

    def run(self, jobs):
        start = monotonic()
        requests = [wire(self.arm,j,n) for n,j in enumerate(jobs)]
        inputs = self.home/'batch'
        inputs.write_text(''.join(json.dumps(r, separators=(',',':'))+'\n' for r in requests))
        prep = monotonic()-start
        print(inputs, file=self.proc.stdin, flush=True)
        self.read('done exited(0)')
        rows = [validate(self.arm,j,q,json.loads(line)) for j,q,line in
                zip(jobs,requests,(self.home/'batch.out').read_text().splitlines(),strict=True)]
        self.stats = dict(wall=monotonic()-start, prep=prep, load=self.load,
                          rss=self.peak, base=self.base)
        return rows

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        if self.proc.poll() is None:
            self.proc.stdin.close()
            try:
                self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(self.proc.pid, 9)
                self.proc.wait()
        self.proc.stdout.close()
        self.log.close()
        self.tmp.cleanup()
