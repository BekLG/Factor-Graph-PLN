def run(execute):
    from evaluation.splits import audit, uai, occupancy
    from unittest import TestCase
    check=TestCase()
    a=b'MARKOV 2 2 2 2 1 0 1 1 2 .5 .5 2 0 1'
    b=b'MARKOV 2 2 2 2 1 1 1 0 2 0.0 1 2 5e-1 0.5'
    m,e=uai(a,b'2 1 0 0 1')
    assert uai(b,b'2 0 1 1 0')==(m,e)
    assert uai(a,b'0')[1]!=e
    with check.assertRaises(ValueError):
        uai(a,b'1 1 2')
    with check.assertRaises(ValueError):
        uai(a+b' 0',b'0')
    rows=[dict(id=str(i),task=t,split=s,model=m,evidence=v) for i,(t,s,v) in
          enumerate([('MAR','held-out','diff'),('PR','development',e),
                     ('MAR','development',e),('MAR','development',e)])]
    audit(rows)
    assert [r['status'] for r in rows]==['leakage','include','include','duplicate']
    assert rows[0]["evidence_variants"]==2
    data=[('train',f'2020-01-0{i} 00:00:00',('a',)) for i in range(1,6)]
    parts=occupancy(data+[data[0],('test',data[1][1],('b',))])
    assert parts['duplicates']==1 and len(parts['conflicts'])==1
    assert list(parts['days'].values())==['development','development','validation','held-out']
    print('PASS model fingerprints, cross-task leakage, evidence and chronological split')
