"""Section 11.2.6 logic fixtures and vanilla PeTTa controls."""
from unittest import TestCase

from evaluation.catalog import ROOT


def run(execute):
    from evaluation.friends import rings, public, tiny
    check = TestCase()
    assert set(tiny()) == {'chain','diamond','recursive','duplicate','independent','fact'}
    data = ROOT/'.datasets'
    if (data/'02_more.html').exists():
        program, meta = public(data)
        assert '0.3::stress(X)' in program and len(meta['queries']) == 28
        assert len(meta['choices']) == 24 and len(meta['facts']) == 9
    try:
        import numpy
    except ImportError:
        pass
    else:
        rows = list(rings())
        assert len(rows)==150 and rows == list(rings())
        for r in rows:
            n = r['n']
            assert n in (4,8,16,32,64) and 0 <= r['replicate'] < 30
            edges = {tuple(e) for e in r['edges']}
            assert len(edges)==len(r['edges']) and all(x!=y for x,y in edges)
            assert all((x, x%n+1) in edges for x in range(1,n+1))
    print('PASS public and derived logic fixtures')
