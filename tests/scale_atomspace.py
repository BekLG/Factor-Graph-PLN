def run(execute):
    from fgscale.atomspace import Store, Stale
    try:
        from hyperon import MeTTa
    except ImportError:
        print('SKIP Hyperon bindings unavailable')
        return
    space = MeTTa().space()
    db = Store(space, 'm1')
    event = db.event('a', ('Visible', 'ball', 'Lab', 2), 1)
    source = db.observation('camera', (.1,.9), 1, [event])
    factor = db.factor('sensor', [1,2], 1, [source], ['theta'])
    db.proof('p', (.7,.4,[7]), 1, [source])
    db.belief('q', .8, 1, [factor])
    db.belief('independent', .2, 1, [])
    db.cache('answer', 42, [factor])
    token = db.checkpoint()
    db.observation('camera', (.1,.9), 1, [event])
    assert db.cached('answer') == 42 and space.atom_count() == 6
    db.observation('camera', (.9,.1), 2, [event])
    assert db.cached('answer') is None and space.atom_count() == 3
    assert db.lookup('Belief','independent') == .2
    for op in (lambda: db.restore(token),lambda: db.observation('camera',(.1,.9),1,[event])):
        try:
            op()
        except Stale:
            continue
        raise AssertionError('accepted stale snapshot')
    db.factor('sensor', [2,1], 2, [source], ['theta'])
    db.belief('q', .3, 2, [factor])
    db.publish('m2',['theta'])
    assert db.lookup('Belief','q') is None
    db.restore(db.checkpoint())
    assert len(db.events('Visible','Lab',2)) == 1
    print('PASS Hyperon invalidation and stale versions')
