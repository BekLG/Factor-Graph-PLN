"""Exercise the shipped programs through the same PeTTa launcher as user files."""
from pathlib import Path

from reference import parse, solve
from validation import compare

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'


def output(execute, name):
    source = (EXAMPLES / f'{name}.metta').read_text()
    return execute(name, source, True).splitlines()


def fetch(execute):
    lines = output(execute, 'fetch')

    def expect(label, value):
        rows = [parse(line) for line in lines if line.startswith(f'({label} ')]
        compare(rows, [[label, value]], f'fetch {label}')

    tv = ['stv', 0.408, 0.15]
    stamp = [1, 3, 4, 10]
    expect('TemporalProof', ['Sentence', [['At', 'Lab', 9, 'Visible'], tv], stamp])
    expect('NativeQuery', [tv, stamp])
    rule = ['Predict', 'Lab', 'Turn', 'Visible', 2]
    direct = ['Sentence', [rule, ['stv', 0.8, 10/11]], list(range(1, 11))]
    expect('NativeBefore', direct)
    expect('NativeAfter', direct)
    expect('VisibilityNow', 153/158)
    expect('FutureSuccess', 187/237)
    print('PASS fetch.metta temporal proof, camera evidence and predictions')


def loop(execute):
    lines = output(execute, 'loop')
    proofs = [parse(line) for line in lines if line.startswith('((stv ')]
    compare(proofs, [[['stv', 0.35184, 0.046116], [1, 2, 3]]], 'loop native proof')

    factors = [
        ['Factor', [['A', 2]], [0.4, 0.6]],
        ['Factor', [['A', 2], ['B', 2]], [[0.98, 0.02], [0.2, 0.8]]],
        ['Factor', [['B', 2], ['C', 2]], [[0.98, 0.02], [0.3, 0.7]]],
        ['Factor', [['C', 2], ['A', 2]], [[0.98, 0.02], [0.5, 0.5]]],
    ]
    _, expected = solve(factors, limit=150, tolerance=1e-9, rate=0.8)
    results = [parse(line) for line in lines if line.startswith('(Result ')]
    compare(len(results), 1, 'loop result count')
    _, status, steps, residual, beliefs = results[0]
    compare([status, steps, residual], ['Converged', expected[2], expected[3]], 'loop convergence')
    compare(sorted(beliefs), sorted(expected[4]), 'loop beliefs')
    for _, name, vector in beliefs:
        compare(sum(vector), 1, f'loop {name} normalization')
    print('PASS loop.metta native proof, convergence and all three marginals')
