"""Use the pinned MeTTa entry points and upstream log-space residual scheduler."""
import json
import math
from pathlib import Path
import select
import subprocess
import tempfile

import run
from fgscale.indexed import Unsupported
from fgscale.residual import Residual


class Host:
    def __init__(self, start=.5, expose=True):
        self.tmp = tempfile.TemporaryDirectory()
        source = Path(self.tmp.name)/'runtime.txt'
        code = run.EXT
        # Append the already computed final messages without changing the recurrence.
        target = '$k $r (BP.read $xs $next))'
        if expose:
            if code.count(target)!=1:
                raise ValueError('changed BP return')
            code = code.replace(target,'$k $r (BP.read $xs $next) $next)')
        if start!=.5:
            pattern = '(Msg $j ($y $n) (BP.norm (BP.ones $n)))'
            if code.count(pattern)!=1:
                raise ValueError('changed initialization')
            code = code.replace(pattern,f'(Msg $j ($y $n) ({1-start} {start}))')
        source.write_text(run.NATIVE+'\n'+code)
        self.proc = subprocess.Popen(['swipl','-q','--stack-limit=2g','-s',
            Path(__file__).resolve().with_name('bp.pl'),'-g','start','-t','halt','--',
            run.ROOT/'vendor/PeTTa/src/metta.pl',source,'-s'],cwd=self.tmp.name,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        if self.read()!='ready':
            raise RuntimeError('host startup')

    def read(self):
        if not select.select([self.proc.stdout],[],[],90)[0]:
            self.proc.kill()
            raise TimeoutError('BP')
        return self.proc.stdout.readline().strip()

    def request(self,**data):
        print(json.dumps(data,allow_nan=False),file=self.proc.stdin,flush=True)
        return json.loads(self.read())

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.proc.stdin.close()
        self.proc.wait(timeout=10)
        self.proc.stdout.close()
        self.tmp.cleanup()


def fixed_point(fs,messages):
    """Rebuild each normalized sum-product target from all other incoming messages."""
    import itertools
    edges = [(i,x) for i,(_,axes,_) in enumerate(fs) for x,_ in axes]
    if len(edges)!=len(messages):
        raise ValueError('missing messages')
    largest = 0.
    for (i,x),old in zip(edges,messages):
        _,axes,t = fs[i]
        weight = [0.,0.]
        for states in itertools.product((0,1),repeat=len(axes)):
            entry = t
            for bit in states:
                entry = entry[bit]
            for (y,_),bit in zip(axes,states):
                if y==x:
                    index = bit
                else:
                    entry *= math.prod(v[bit] for (k,z),v in zip(edges,messages) if z==y and k!=i)
            weight[index] += entry
        if not sum(weight):
            return None
        largest = max(largest,sum(abs(v/sum(weight)-p) for v,p in zip(weight,old)))
    return largest


def solve(host,fs,goal,schedule,limit=600,rate=.8,tol=1e-9,start=.5):
    if schedule=='synchronous':
        result = host.request(op='solve',fs=fs,limit=limit,tol=tol,rate=rate)
        if not result:
            return dict(status='NoResult',score=None)
        _,state,n,delta,beliefs,*extra = result
        messages = [v for _,_,_,v in extra[0]] if extra else []
    else:
        try:
            graph = Residual(fs)
            if start!=.5:
                graph.messages = [[math.log(1-start),math.log(start)] for e in graph.edges]
                graph._prepare()
            _,state,n,delta,beliefs = graph.run(limit*len(graph.edges),tol,rate,8)
            messages = [[math.exp(x) for x in v] for v in graph.messages]
        except Unsupported:
            return dict(status='Unsupported',score=None)
    score, = [v[1] for _,x,v in beliefs if x==goal]
    return dict(status=state,score=score,iterations=n,delta=delta,beliefs=beliefs,
                messages=messages,post_residual=fixed_point(fs,messages) if messages else None)
