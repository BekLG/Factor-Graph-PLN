from test_elimination import evaluate
from validation import CASES, compare


def run(execute):
    graphs = [CASES[k]['factors'] for k in CASES] + [
        '((Factor ((A 2)) (1 0)) (Factor ((A 2) (B 2)) ((1 3) (4 0))) (Factor ((A 2)) (1 0)))',
        '((Factor ((A 2) (B 3) (C 2)) (((1 2) (0 1) (3 0)) ((3 2) (2 0) (0 1)))))']
    for fs in graphs:
        args = f'{fs} 150 0.000000001 0.8'
        native, fast = evaluate(execute, f'(BP.run {args})', f'(Fast.run {args})')
        compare(fast, native, 'indexed parity')
    from fgscale.indexed import Graph
    from reference import parse
    graph = Graph(parse(graphs[3]))
    graph.sweep(1)
    compare(graph.reads, 18, 'one visit per diamond table entry')
    compare(len(graph.edges), 9, 'distinct incidences')
