from validation import compare


def run(execute):
    from evaluation.cases import designs, make
    from evaluation.methods import oracle, numerical, petta
    cases = list(designs())
    for config in [cases[0],cases[1],cases[5],cases[6],cases[7],cases[-4]]:
        data = make(config,77)
        ref = oracle(data)
        assert ref['source'] in ('enumeration','chain')
        if config['name'].startswith('chain'):
            compare(ref['logz'],0,'normalized chain')
        rows = petta(execute,[data], 'single')
        for r in rows:
            if r['method']=='hybrid' and r['status']=='Exact':
                compare(r['p'],ref['p'][-1:],'exact target')
        if config['n'] == 3:
            results = numerical(config,77,'all')
            assert all(len(r['p']) == 3 for r in results)
            assert {r['method'] for r in results} >= {'sync','residual','importance'}
            assert {r['phase'] for r in results} == {'cold','warm','update'}
            if config['name']=='chain3':
                for r in results:
                    if r['method']=='sync':
                        expected=oracle(make(config,77,r['phase']=='update'))['p']
                        assert max(abs(a-b) for a,b in zip(expected,r['p'])) < 1e-7
