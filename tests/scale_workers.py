import json
import sys
from reference import parse
from validation import CASES, compare


def run(execute):
    from fgscale.workers import Coordinator, components, scenarios, solve
    ring = parse(CASES['ring_11']['factors'])
    fs = ring + [['Factor',[['Z',2]],[0,1]]]
    jobs = components(fs, 3)
    compare(len(jobs),2,'component count')
    mixed = scenarios([['Param','p',[['Y',2]]], ['Param','p',[['Z',2]]]],
                      {'hi':{'p':[1,3]},'lo':{'p':[3,1]}},3)
    jobs += mixed
    for job in jobs:
        job['settings'] = {'rate':1,'tolerance':1e-12}
    parallel = Coordinator(3).run(jobs,workers=2)
    coordinator = Coordinator(3)
    # Kill the first child before it emits a result. Retry only that batch.
    fail = [sys.executable,'-c','import sys; sys.exit(17)']
    result = coordinator.run(jobs+[jobs[0]], workers=2, commands=[fail,[sys.executable,'-B','-m','fgscale.workers']])
    compare(list(result.items()),list(parallel.items()),'worker retry parity')
    compare(coordinator.retries,1,'worker replacement')
    compare(len(result),4,'duplicate tasks')
    for job in jobs:
        compare(result[job['id']],solve(job)['answer'],'serial parity')
    compare(result['scenario:hi'][-1][-1][2][1],.75,'shared parameter')
    restored = Coordinator(3,json.loads(json.dumps(coordinator.checkpoint())))
    compare(list(restored.run(jobs[::-1],workers=2).items()),list(result.items()),'replay')
    bad = [dict(jobs[0],version=2),dict(jobs[0],factors=ring[:-1]),
           dict(jobs[0],id='component:bad')]
    for job in bad:
        try:
            coordinator.run([jobs[0],job])
        except ValueError:
            continue
        raise AssertionError('accepted stale, conflicting or overlapping partition')
    print('PASS parallel components and scenarios, duplicate delivery, retries and recovery')
