def run(execute):
    from evaluation.structure import profile, bif, width
    from unittest import TestCase
    tree=profile([2,3,2,2],[(0,),(0,1),(1,2)])
    assert tree['width_upper']==1 and tree['components']==2
    assert tree['primal_cycles']==tree['factor_cycles']==0
    assert tree['cardinalities']=={2:3,3:1} and tree['arities']=={1:1,2:2}
    clique=profile([2]*4,[(0,1,2,3)])
    assert clique['width_upper']==3 and clique['density']==1
    assert clique['primal_cycles']==3 and clique['factor_cycles']==0
    cycle=profile([2]*4,[(0,1),(1,2),(2,3),(3,0)])
    assert cycle['width_upper']==2 and cycle['factor_cycles']==1
    assert width({0:{1,2},1:{0,2},2:{0,1}},budget=0)==(2,True)
    assert bif('variable x { type discrete [2] { a,b }; } probability ( x ) { table 0,1; }')==([2],[(0,)])
    with TestCase().assertRaises(ValueError):
        bif('variable x { type discrete [2] { a,b }; }')
    print('PASS structural metadata, disconnected tree, clique and cycle')
