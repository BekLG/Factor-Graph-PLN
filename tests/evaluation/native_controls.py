"""Run the same pinned PLN.Query with the extension absent or present."""
from dataclasses import asdict

from reference import parse
from .premises import controls
from .workloads import STEPS, TASKS, BELIEFS


def classify(answer, retrieved, unavailable=None):
    if answer:
        return 'answered'
    if unavailable:
        return unavailable
    return 'inference-failure' if retrieved else 'retrieval-miss'


def native_run(execute, extended):
    fixtures = controls()
    fixtures.update(filtered=fixtures['chain'], exhausted=fixtures['chain'])
    program, records = [], {}
    for name,(premises,goal) in fixtures.items():
        # Two deliberately induced failures with a positive unrestricted control.
        selected = premises[:-1] if name=='filtered' else premises
        steps = 0 if name=='exhausted' else STEPS
        kb = '('+' '.join(p.sentence() for p in selected)+')'
        query = f'(PLN.Query {kb} {goal} {steps} {TASKS} {BELIEFS})'
        program.append(f'!(println! (Result {name} {query}))')
        records[name] = dict(goal=goal, premises=[asdict(p) for p in premises],
                             retrieved=[p.stamp for p in selected], budgets=[steps,TASKS,BELIEFS])
    agenda = []
    for line in execute('native_controls','\n'.join(program),extended).splitlines():
        if line.startswith('(SELECTED '):
            agenda.append(parse(line)[1])
        if line.startswith('(Result '):
            _,name,answer = parse(line)
            expected = {'unsupported':'unsupported','retract':'unsupported','overlap':'ineligible'}
            records[name].update(answer=answer,agenda=agenda,
                status=classify(answer, name!='filtered', expected.get(name)),
                canonical_stamp=sorted(set(answer[1])) if answer else [])
            agenda = []
    if any('answer' not in r for r in records.values()):
        raise ValueError('missing PeTTa control result')
    return records
