def run(execute):
    from evaluation.paths import paths, reports, compare
    from evaluation.conceptnet import index
    edges=[(i,'IsA',a,b,.8) for i,(a,b) in enumerate(
        [('A','B'),('B','C'),('A','D'),('D','C'),('B','A')],1)]
    graph=index(edges,set())
    assert len(list(paths(graph,'A','C',2)))==2
    assert not list(paths(graph,'A','C',4))
    rows=compare(execute,[reports(edges[:2],kind,1) for kind in
                          ['clean','overlap','contradict']])
    assert abs(rows[0]['Plugin']-1)<1e-8 and abs(rows[0]['Jeffreys']-.812)<1e-8
    assert abs(rows[1]['Jeffreys']-rows[0]['Jeffreys'])<1e-9
    assert rows[2]['Jeffreys']<rows[1]['Jeffreys']
    print('PASS path length, shared evidence and contradicting report')
    from evaluation.paths import decision
    assert [decision(x) for x in (.5-1e-11,.5,.5+1e-11,.49,.51)]==[0,0,0,-1,1]
