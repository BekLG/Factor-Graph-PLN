from itertools import combinations
from math import log

from reference import parse
from test_elimination import evaluate
from validation import CASES, compare


def run(execute):
    case = CASES['ring_11']
    out, = evaluate(execute, f"(Fast.residual {case['factors']} 10000 0.000000000001 0.8 5)")
    compare(out[1],'Converged','async')
    compare(round(out[-1][-1][-1][1],8), case['bp'], 'fixed point')
    from fgscale.residual import Residual
    fs = parse(CASES['chain_11']['factors']) + [['Factor',[['Y',2]],[1,2]]]
    graph = Residual(fs)
    graph.run(500,1e-12,1,2)
    graph.replace(0,[.1,.9])
    graph.visited.clear()
    warm = graph.run(500,1e-12,1,2)
    fs[0][2] = [.1,.9]
    compare(warm[-1], Residual(fs).solve(rate=1)[-1], 'warm vs cold tree')
    if 3 in graph.visited or graph.fair_turns == 0:
        raise AssertionError('unaffected component or missing fair turns')
    graph.replace(0,[0,1])
    compare(graph.resets,1,'support change')
    fs[0][2] = [0,1]
    compare(graph.run(500,1e-12,1,2)[-1],Residual(fs).solve(rate=1)[-1],'reset')
    # Strong attractive coupling on K4 has symmetry-broken fixed points.
    model = [['Factor',[[x,2],[y,2]],[[100,1],[1,100]]] for x,y in combinations('ABCD',2)]
    cold = Residual(model).run(500,1e-10,.8,4)
    hot = Residual(model)
    hot.messages = [[log(.01),log(.99)] for _ in hot.messages]
    shifted = hot.run(5000,1e-10,.8,4)
    if shifted[1] != 'Converged' or shifted[-1][0][2][1]-cold[-1][0][2][1] < .4:
        raise AssertionError('expected distinct fixed points')
