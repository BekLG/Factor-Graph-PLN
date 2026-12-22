"""Enumerate ancestor switches on the imported graph and compare with ProbLog."""
from importlib.metadata import version
from math import isclose

from fgscale.importers import logic
from .import_check import probabilities
from .splits import write


def enumerate_queries(program, name):
    return dict(probabilities(logic(program, name)))


def verify(programs, output):
    from problog import get_evaluatable
    from problog.program import PrologString
    results = {}
    for name, program in programs.items():
        answers = get_evaluatable().create_from(PrologString(program)).evaluate()
        expected = {str(x):p for x,p in answers.items()}
        actual = enumerate_queries(program,name)
        if expected.keys()!=actual.keys() or any(
                not isclose(p, expected[x], abs_tol=1e-12, rel_tol=0.) for x,p in actual.items()):
            raise ValueError(f'possible-world disagreement in {name}')
        results[name] = dict(worlds=actual, problog=expected,
                             max_error=max(abs(p-expected[x]) for x,p in actual.items()))
    write(output,'worlds.json',dict(problog=version('problog'),results=results))
