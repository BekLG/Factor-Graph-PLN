def run(execute):
    from evaluation.budgets import classify, requests
    from evaluation.conceptnet import measure
    facts = [(i,'IsA',x,y,.8) for i,(x,y) in enumerate(
        [('A','B'),('B','C'),('A','C')],1)]
    jobs = list(requests(facts, [1,2,4]))
    assert len(jobs)==3 and jobs[0][1] is None and jobs[1][1]==jobs[2][1]
    assert jobs[1][0]['edges']==[1,2]
    r, = measure(execute,[jobs[1][1]])
    assert classify(r,'pln',0)=='hit' and classify(r,'bp',101)=='timeout'
    assert classify(dict(r,pln=[]),'pln',0)=='abstain'
    assert classify({},'bp',0)=='error'
    assert classify(dict(r,bp=.4),'bp',0)=='below'
    assert classify(dict(r,bp_status='Limit'),'bp',0)=='limit'
