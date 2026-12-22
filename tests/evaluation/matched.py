"""Positive controls for the narrowly supported strength comparisons."""
from dataclasses import replace
from math import isclose

from audit import render
from fgscale.importers import bif, logic, uai
from .friends import tiny
from .premises import Premise
from .rational import enumerate_model
from .translation import translate
from .workloads import timed, STEPS, TASKS, BELIEFS


def controls():
    source = """variable Rain { type discrete [2] { no, yes }; }
    variable Flood { type discrete [2] { no, yes }; }
    probability (Rain) { table .4,.6; }
    probability (Flood | Rain) { (no) .98,.02; (yes) .2,.8; }"""
    network = bif(source,'authored-rain')
    prior = Premise(('X0',),.6,.5,1)
    rule = Premise(('X0','X1'),.8,.75,2)
    yield 'BIF', network, (prior,rule)
    for state in (0,1):
        observed = replace(network,evidence=(('Rain',state),))
        yield 'BIF', observed, (Premise(('X0',),float(state),1.,3+state),rule)
    yield 'MAR', uai('MARKOV 1 2 1 1 0 2 2 3','authored-unary'), (prior,)
    yield 'ProbLog', logic(tiny()['fact'],'authored-fact'), (prior,)


def expression(model, premises, mapping, graph):
    if graph:
        factors = render(model.project('dense'))
        symbol = model.symbols[mapping['target']]
        return f'(VE.run {factors} {symbol} () ())'
    kb = '('+' '.join(p.sentence() for p in premises)+')'
    return f"(PLN.Query {kb} {mapping['goal']} {STEPS} {TASKS} {BELIEFS})"


def validate_controls(execute):
    rows = []
    requests = [[],[]]
    for task,model,premises in controls():
        mapping = translate(task,model,premises)
        target = mapping['target']
        ref = enumerate_model(model)[1][target][1]
        rows.append(dict(task=task,target=target,evidence=model.evidence,reference=ref))
        for graph in (False,True):
            requests[graph].append(expression(model,premises,mapping,graph))
    native = timed(execute,requests[0],False)
    graph = timed(execute,requests[1],True)
    for row,(_,proof),(_,answer) in zip(rows,native,graph):
        if answer[0]!='Exact':
            raise ValueError(f'missing answer for {row}')
        row.update(native=proof,graph=answer[3][2][1],status='matched' if proof else 'abstention')
        if any(not isclose(value,row['reference'],abs_tol=1e-10,rel_tol=0.)
               for value in [row['graph']] + ([proof[0][1]] if proof else [])):
            raise ValueError(f'incompatible translation {row}')
    return rows
