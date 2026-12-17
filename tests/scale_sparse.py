from test_elimination import evaluate
from validation import CASES, compare


def run(execute):
    ring = CASES['ring_11']['factors']
    sparse = '((Factor ((A 2)) (1 3)) (Sparse ((A 2) (B 2)) (((0 1) 1) ((1 0) 1))))'
    result, = evaluate(execute, f'(Fast.batch ({ring} {sparse}) 150 0.0000000000001 0.8)')
    compare(round(result[0][-1][-1][2][1],8), CASES['ring_11']['bp'], 'log parity')
    compare(result[1][-1][1], ['Belief','B',[.75,.25]], 'deterministic')
    from fgscale.sparse import LogGraph
    fs = [['Factor',[['A',2]],[1e-250,1]], ['Factor',[['A',2]],[1,1e-250]]]*4
    compare(LogGraph(fs).solve(rate=1)[-1][0][2], [.5,.5], 'underflow')
    big = LogGraph([['Sparse',[['A',1000],['B',1000]], [[[4,8],1]]]])
    compare(len(big.tables[0]), 1, 'sparse storage')


def benchmark(execute):
    from statistics import median
    from reference import parse
    graphs = '(' + ' '.join(c['factors'] for c in CASES.values()) + ')'
    runs = ('(collapse (let $g (superpose $graphs) (BP.run $g 150 0.000000001 0.8)))',
            '(Fast.batch $graphs 150 0.000000001 0.8)')
    samples = []
    for expr in runs:
        line = (f'!(println! (let* (($graphs {graphs}) ($start (current-time)) '
                f'($out {expr}) ($end (current-time))) (Timing (- $end $start) $out)))\n')
        rows = [parse(s) for s in execute('batch',line*6,True).splitlines() if s.startswith('(Timing ')]
        compare(len(rows),6,'repetitions')
        compare(len(rows[0][2]),len(CASES),'batch size')
        for _,_,results in rows:
            compare(results,rows[0][2],'stable results')
        samples.append((median(t for _,t,_ in rows[1:])*1000,rows[0][2]))
    compare(samples[0][1], samples[1][1], 'kernel parity')
    print('12 frozen graphs, one warmup, median ms over five batches inside PeTTa')
    print(f'MeTTa {samples[0][0]:.3f}   Janus log batch {samples[1][0]:.3f}')
