"""Pairwise checks on answers for one model and evidence assignment."""
from itertools import combinations


def compare(answers):
    pairs = []
    for a,b in combinations((r for r in answers if r['status']=='exact'),2):
        record = dict(sources=[a['source'],b['source']], disagree=[],
                      probability_error=None, ln_z_error=None)
        left, right = a.get('rows'), b.get('rows')
        if left is not None and right is not None:
            if left.keys()!=right.keys() or any(len(row)!=len(right[x]) for x,row in left.items()):
                record.update(reason='different marginal domains')
                record['disagree'].append('MAR')
            else:
                error, x, i = max((abs(p-right[x][i]), x, i)
                                  for x,row in left.items() for i,p in enumerate(row))
                record.update(probability_error=error, variable=x, state=i)
                if error > 1e-8:
                    record['disagree'].append('MAR')
        if a.get('ln_z') is not None and b.get('ln_z') is not None:
            error = abs(a['ln_z']-b['ln_z'])
            record.update(ln_z_error=error)
            if error > 1e-6:
                record['disagree'].append('PR')
        pairs.append(record)
    return pairs
