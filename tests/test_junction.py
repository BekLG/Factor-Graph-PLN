from math import log

from audit import enumerate_joint
from reference import assignments, graph, lookup, parse
from test_elimination import evaluate
from validation import CASES, compare


def project(factor, keep):
    scope, table = graph([factor])[1]
    sums = {}
    for a in assignments(scope):
        key = tuple(a[x] for x in keep)
        sums[key] = sums.get(key, 0) + lookup(table, scope, a)
    return [sums[k] for k in sorted(sums)]


def run(execute):
    fs = CASES['diamond_11']['factors']
    expressions = []
    for state in (0, 1):
        jt = f'(JT.build {fs} ((D {state})) 64)'
        expressions.extend([jt, f'(JT.ask {jt} A)', f'(VE.run {fs} A ((D {state})) ())'])
    results = evaluate(execute, *expressions, f'(JT.build {fs} () 63)')
    compare(results[-1][0], 'OverBudget', 'preflight')
    for state in (0, 1):
        (tag, logz, nodes), answer, ve = results[state*3:state*3+3]
        z, exact = enumerate_joint(parse(fs) + [['Factor',[['D',2]],[1-state,state]]])
        compare([tag,logz], ['Calibrated',log(z)], 'junction partition')
        compare(answer, ve[-1], 'repeated query')
        tables = {x: f for _, x, parent, f in nodes}
        scopes = {x: set(graph([f])[1][0]) for x, f in tables.items()}
        compare(sorted(tables), sorted(exact), 'coverage')
        for _, x, parent, f in nodes:
            compare(project(f, [x]), exact[x], x)
            if parent != 'Root':
                sep = sorted(scopes[x] & scopes[parent])
                compare(project(f, sep), project(tables[parent], sep), 'separator')
        for v in exact:
            # A connected subtree has exactly one highest clique.
            roots = [x for _, x, p, _ in nodes if v in scopes[x] and v not in scopes.get(p, set())]
            compare(len(roots), 1, 'running intersection')
    print('PASS calibrated cliques, separators, evidence changes and budget')
