"""Pinned cyclic program and separately identified derived logic workloads."""
from hashlib import sha256
import json

from fgscale.importers import logic
from .catalog import acquire, fixture, registry
from .splits import write


def public(cache):
    source = next(r for r in registry() if r['format']=='problog')
    raw = fixture(acquire(source,cache,None).read_text(encoding='utf8'))
    program = raw.decode()
    model = logic(program,source['file'])
    facts = [x.strip()[:-1] for x in program.splitlines() if x.startswith(('person(','friend('))]
    choices = {f.child:f.values[1] for f in model.factors if f.child.startswith('@choice')}
    return program, dict(sha256=sha256(raw).hexdigest(), facts=facts,
                         queries=model.queries, choices=choices)


def tiny():
    return {
        'fact':'0.6::a. query(a).',
        'chain':'0.6::a. 0.8::b :- a. 0.7::c :- b. query(c).',
        'diamond':'0.6::a. 0.8::b :- a. 0.7::c :- a. d :- b. d :- c. query(d).',
        'recursive':'0.3::a. 0.2::b :- a. a :- b. query(a). query(b).',
        'duplicate':'0.6::a. b :- a,a. b :- a. query(b).',
        'independent':'0.6::a. 0.6::b. c :- a. c :- b. query(c).',
    }


def rings():
    from numpy.random import Generator, PCG64
    for n in (4,8,16,32,64):
        for rep in range(30):
            key = f'1977|ProbLog|ring-{n}|{rep}|edges'
            seed = int.from_bytes(sha256(key.encode()).digest()[:8],'big')
            rng = Generator(PCG64(seed))
            edges = [[x,y] for x in range(1,n+1) for y in range(1,n+1)
                     if x!=y and (y==x%n+1 or rng.random()<1/n)]
            yield dict(id=f'ring-{n}-{rep}', n=n, replicate=rep, seed=seed, edges=edges)


def ring_program(record, program):
    facts = [f'person({x}).' for x in range(1,record['n']+1)]
    facts.extend(f'friend({x},{y}).' for x,y in record['edges'])
    return '\n'.join(facts)+'\n'+program[program.index('0.3::stress'):]


def prepare(cache, output):
    import numpy as np
    program, metadata = public(cache)
    write(output,'logic.json',dict(public=metadata, derived=tiny(), numpy=np.__version__,
          primitive_ids='record ID / predicate(ordered ground arguments)'))
    with (output/'rings.jsonl').open('w') as stream:
        for row in rings():
            row['sha256'] = sha256(ring_program(row,program).encode()).hexdigest()
            stream.write(json.dumps(row,separators=(',',':'))+'\n')
    from .worlds import verify
    verify(dict(public=program, **tiny()), output)
