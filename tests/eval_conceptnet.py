def run(execute):
    from evaluation.conceptnet import split, index, retrieve, measure, exact
    # Removing both shortcuts at once destroys A->B->D but preserves B->C->D.
    facts = [(i, 'IsA', x, y, .8) for i, (x,y) in enumerate(
        [('A','B'), ('B','C'), ('C','D'), ('B','D'), ('A','D')], 1)]
    held, goals = split(facts)
    assert held == {('A','D'), ('B','D')} and goals == {('B','D'): ['C']}
    graph = index(facts, held)
    assert len(retrieve(graph, 'B', 1)) == 1
    assert retrieve(graph, 'D') == []
    edges = retrieve(graph, 'B')
    assert [x[0] for x in edges] == [2,3]
    row, = measure(execute, [('B','D',edges)])
    assert row['pln'][0][1] == 1 and set(row['pln'][1]) == {0,2,3}
    assert row['bp_status'] == 'Converged'
    assert abs(row['bp'] - (.9*.9 + .1*.02)) < 1e-8
    assert abs(exact('B','D',edges) - .812) < 1e-12
    from evaluation.conceptnet_updates import restore
    result = restore('B','D',edges,3)
    assert abs(result['cold_p']-.812) < 1e-8
    assert abs(result['warm_p']-.812) < 1e-8
    assert result['warm_writes'] < result['cold_writes']
    print('PASS ConceptNet holdout, retrieval, native evidence, exact reference and BP updates')
