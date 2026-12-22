"""Select a task-specific independent answer before exposing values for scoring."""
from collections import Counter
import gzip
import json
from math import fsum, isfinite

from .catalog import ROOT
from .overlap import compare
from .splits import write


def family(name):
    # A variant such as libdai:jtree belongs to the libdai implementation.
    identity = name.partition(':')[0].strip().casefold()
    if not identity:
        raise ValueError('missing solver family')
    return identity


def usable(answer, task):
    if task == 'PR':
        z = answer.get('ln_z')
        return z is not None and isfinite(z)
    rows = answer.get('rows')
    return bool(rows) and all(row and all(0 <= p <= 1 for p in row)
                              and abs(fsum(row)-1) <= 1e-8 for row in rows.values())


def select(answers, task, candidate):
    if task not in ('MAR','PR'):
        raise ValueError('unknown reference task')
    own = family(candidate)
    exact = [a for a in answers if a['status']=='exact' and usable(a,task)]
    impossible = [a for a in answers if a['status']=='impossible']
    # An unresolved discrepancy blocks the entire quantity, even if one of
    # the disagreeing implementations is now the candidate being evaluated.
    if (exact and impossible) or any(task in p['disagree'] for p in compare(exact)):
        return dict(status='quarantined',reason='exact references disagree')
    independent = {family(a['source']):a for a in exact if family(a['source'])!=own}
    if independent:
        chosen = next((independent[s] for s in ('enumeration','libdai','pgmpy','numpy-ve')
                       if s in independent), next(iter(independent.values())))
        verified = len(independent)>1 or 'enumeration' in independent
        return dict(status='verified-exact' if verified else 'single-exact',
                    source=chosen['source'], contributors=sorted(independent),
                    value=chosen['rows' if task=='MAR' else 'ln_z'])
    if any(family(a['source'])!=own for a in impossible):
        return dict(status='impossible',reason='zero mass')
    estimates = [a['source'] for a in answers if a['status']=='approximate'
                 and family(a['source'])!=own and usable(a,task)]
    if estimates:
        return dict(status='approximate',contributors=estimates)
    return dict(status='unknown',reason='no independent usable reference')


def decisions(output, candidate):
    report = json.loads((output/'references.json').read_text())
    with gzip.open(output/'reference-answers.json.gz','rt') as stream:
        answers = json.load(stream)
    for case in report['cases']:
        for task, name in case['inputs'].items():
            quantity = 'MAR' if task=='BIF' else task
            yield name, select(answers[case['id']],quantity,candidate)


def for_input(name, candidate, output=ROOT/'benchmarks'):
    """Look up an unmodified pinned input. Changed evidence requires new answers."""
    for key, decision in decisions(output,candidate):
        if key == name:
            return decision
    return dict(status='unknown',reason='no such development input')


def coverage(output):
    # Eligibility for an unrelated solver. Always reselect for actual scoring.
    rows = {key:{k:v for k,v in decision.items() if k!='value'}
            for key,decision in decisions(output,'independent-candidate')}
    counts = Counter(r['status'] for r in rows.values())
    write(output,'reference-coverage.json',dict(counts=dict(counts),inputs=rows))
    print('Input coverage',dict(counts))
