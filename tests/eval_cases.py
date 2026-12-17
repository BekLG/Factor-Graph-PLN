def run(execute):
    from evaluation.cases import designs, make, seeds, cells, CAP
    configs = list(designs())
    assert len(set(seeds())) == len(seeds()) >= 30
    assert make(configs[0], seeds()[1]) == make(configs[0], seeds()[1])
    assert make(configs[0], seeds()[1]) != make(configs[0], seeds()[2])
    assert all(cells(make(c,1)['fs']) <= CAP for c in configs[:-1])
    assert cells(make(configs[-1],1)['fs']) > CAP
    for key in ('n','arity','states','hard','strong','cycle','density'):
        assert len({c[key] for c in configs}) > 1, key
    for c in configs:
        x = make(c,7)
        assert x['fs'][1:] == make(c,7,True)['fs'][1:]
        assert x['fs'][0] != make(c,7,True)['fs'][0]
