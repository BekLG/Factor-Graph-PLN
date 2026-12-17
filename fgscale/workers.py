"""Independent, replayable batches of log BP jobs over a JSON stdin/stdout transport."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from .sparse import LogGraph, Unsupported


def components(factors, version):
    """Find connected components by factor occurrence, retaining parallel factors."""
    by_var = {}
    for index, (_, axes, _) in enumerate(factors):
        for x, _ in axes:
            by_var.setdefault(x, []).append(index)
    seen = set()
    jobs = []
    for start in range(len(factors)):
        if start in seen:
            continue
        todo = [start]
        part = []
        while todo:
            i = todo.pop()
            if i in seen:
                continue
            seen.add(i)
            part.append(i)
            for x,_ in factors[i][1]:
                todo.extend(by_var.pop(x, ()))
        jobs.append(dict(id=f'component:{start}', version=version,
                         factors=[factors[i] for i in sorted(part)]))
    return jobs


def scenarios(templates, bindings, version):
    jobs = []
    for name, values in sorted(bindings.items()):
        fs = []
        for tag,x,y in templates:
            fs.append(['Factor',y,values[x]] if tag == 'Param' else [tag,x,y])
        jobs.append(dict(id=f'scenario:{name}', version=version, factors=fs))
    return jobs


def signature(job):
    payload = json.dumps(job,sort_keys=True,allow_nan=False).encode()
    return sha256(payload).hexdigest()


def solve(job):
    try:
        result = LogGraph(job['factors']).solve(**job.get('settings',{}))
    except Unsupported:
        result = ['Unsupported']
    return dict(id=job['id'],version=job['version'],digest=signature(job),answer=result)


def transport(command, jobs, timeout):
    proc = subprocess.run(command, input=json.dumps(jobs,allow_nan=False), text=True,
                          capture_output=True,check=True,timeout=timeout,
                          cwd=Path(__file__).resolve().parents[1])
    return json.loads(proc.stdout)


class Coordinator:
    """Only publish complete batches, in stable ID order, at the active version."""
    def __init__(self, version, checkpoint=None):
        self.version = version
        self.completed = {}
        self.retries = 0
        if checkpoint is not None:
            if checkpoint['version'] != version:
                raise ValueError('stale checkpoint')
            self.completed = deepcopy(checkpoint['completed'])

    def checkpoint(self):
        return deepcopy(dict(version=self.version,completed=self.completed))

    def _validate(self, job, result):
        if (result['version'] != self.version or result['id'] != job['id']
                or result['digest'] != signature(job)):
            raise ValueError('stale or conflicting result')

    def run(self, jobs, workers=2, commands=None, timeout=60):
        if workers < 1:
            raise ValueError('positive worker count required')
        commands = commands or [[sys.executable,'-B','-m','fgscale.workers']]
        unique, owners = {}, {}
        for job in jobs:
            key = job['id']
            if job['version'] != self.version or unique.setdefault(key,job) != job:
                raise ValueError('stale or conflicting input')
            if key.startswith('component:'):
                for _,scope,_ in job['factors']:
                    for x,_ in scope:
                        if owners.setdefault(x,key) != key:
                            raise ValueError('component boundary splits a variable')
            if key in self.completed:
                self._validate(job,self.completed[key])
        pending = [unique[k] for k in sorted(unique) if k not in self.completed]
        batches = [pending[i::workers] for i in range(min(workers,len(pending)))]

        def dispatch(pair):
            i, batch = pair
            command = commands[i % len(commands)]
            try:
                reply = transport(command,batch,timeout)
                return reply, 0
            except (subprocess.SubprocessError, OSError, json.JSONDecodeError):
                return transport(commands[(i+1) % len(commands)],batch,timeout), 1

        ready = {}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for batch,(reply,retried) in zip(batches,pool.map(dispatch,enumerate(batches))):
                self.retries += retried
                if len(reply) != len(batch):
                    raise ValueError('incomplete batch')
                for job, result in zip(batch,reply):
                    self._validate(job,result)
                    ready[job['id']] = result
        self.completed.update(ready)
        return {k:deepcopy(self.completed[k]['answer']) for k in sorted(unique)}


if __name__ == '__main__':
    json.dump([solve(job) for job in json.load(sys.stdin)],sys.stdout,allow_nan=False)
