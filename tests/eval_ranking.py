def run(execute):
    from evaluation.ranking import metrics, rank, cases
    from math import isclose
    assert all(map(isclose,rank([(1,1),(1,0),(1,1)]),(5/6,2/3,1.)))
    r=metrics([dict(x='a',label=y,score=s) for y,s in
               [(1,.8),(0,.9),(None,1.),(0,None),(1,None)]])
    assert r['precision']==.5 and r['recall']==.5 and r['coverage']==.5
    assert r['mrr']==.5 and r['hits1']==0
    facts=[(1,'IsA','bee','insect',.8),(2,'IsA','bee','group',.9),
           (3,'IsA','group','gathering',.9)]
    rows=list(cases(facts, [('bee','animal','insect','mammal','gathering','unknown')]))
    assert all(1 not in r['edges'] for r,j in rows)
    assert [j is not None for r,j in rows]==[False,False,True,False]
