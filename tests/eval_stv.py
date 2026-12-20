def run(execute):
    from evaluation.stv import analyse, cells, make, mirror, record, solve
    assert len(cells()) == 1323
    # bench4 chain, dup chain6 (merged duplicates) and nosource chain6 (no source on A), small counts.
    probs = [make(pid,*cells()[pid]) for pid in (0,960,1263)]
    assert probs[0] == make(0,*cells()[0])
    got, count = solve(execute,probs)
    assert count == dict(processes=4,failures=0), count
    recs = [record(p,got) for p in probs]
    for p,r in zip(probs,recs):
        for name,mode in (('oldVE','old'),('newVE','Jeffreys'),('plugVE','Plugin')):
            assert all(abs(a-b) < 1e-12 for a,b in zip(r[name],mirror(p,mode))), name
        assert all(abs(b[0]-a) < 1e-12 and b[2] <= a <= b[3] for a,b in zip(r['newVE'],r['conf']))
        assert None not in r['oldBP'] + r['newBP'] + r['plugBP']
    assert recs[0]['plugVE'] == recs[0]['oldVE'] and recs[1]['plugVE'] != recs[1]['oldVE']
    assert abs(recs[2]['conf'][0][1]-0.5) < 1e-6
    rows = analyse(recs)
    assert [r[1] for r in rows[:4]] == ['G2 VE','G2 BP','G2','G3']
    print('PASS STV evaluation smoke check: 3 problems in 4 PeTTa processes match their Python copies')
