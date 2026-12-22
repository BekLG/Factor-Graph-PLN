def run(execute):
    from evaluation.changes import sequence, transplant
    from fgscale.residual import Residual
    edges=[(1,'IsA','A','B',.8),(2,'IsA','B','C',.8)]
    extra=(3,'IsA','C','D',.7)
    rows=list(sequence('A','C',edges,extra,0))
    assert [r['operation'] for r in rows]==['add','revise','retract','grow','shrink']
    assert abs(rows[2]['warm_p']-.812)<1e-8
    assert rows[0]['warm_p']>.812 and rows[1]['warm_p']<.812
    assert all(r['max_difference']<1e-7 for r in rows)
    assert rows[3]['nodes']==4 and rows[4]['nodes']==3
    one=['Factor',[['A',2]],[.2,.8]]
    old=Residual([one])
    old.run(100,1e-9,.8,8)
    # The old message must not be copied when the same ID has changed support.
    new=transplant(old,{1:one},{1:['Factor',[['A',2]],[1.,0.]]})
    assert new.messages[0][0]==new.messages[0][1]
    print('PASS cached and fresh evidence and topology transitions')
