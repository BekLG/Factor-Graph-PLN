from test_elimination import evaluate
from validation import CASES, compare


def run(execute):
    ring = CASES['ring_11']
    stats, = evaluate(execute, f"(Profile.run {ring['factors']} {ring['query'][11:-1]} 10)")
    compare(stats[:3], ['Profile', 7, 26], 'queued messages and table entries per sweep')
    if len(stats[3]) != 6 or min(stats[3]) < 0:
        raise AssertionError(stats)


def report(execute):
    import resource
    import sys

    print('microseconds per call, mean of 50 after warmup')
    print('case edges table_reads compile contract normalize lookup proof allocate peak_child_KiB')
    for name in ('chain_11', 'ring_11', 'diamond_11', 'two_loops_11'):
        case = CASES[name]
        expression = f"(Profile.run {case['factors']} {case['query'][11:-1]} 50)"
        (_, edges, reads, times), = evaluate(execute, expression)
        rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        if sys.platform == 'darwin':
            rss /= 1024
        print(name, int(edges), int(reads), *(round(t, 2) for t in times), int(rss))
