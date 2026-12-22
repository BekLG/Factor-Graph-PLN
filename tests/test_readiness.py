"""Development harness contracts before held-out execution."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase


def run():
    from evaluation.watchdog import attempt
    check = TestCase()
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/'attempts.json'
        def run_job(name, program, deadline=4., memory=128):
            return attempt(path,name,[sys.executable,'-S','-c',program],deadline,memory*2**20)
        timeout = run_job('wait','import time; time.sleep(10)',.15)
        assert timeout['status']=='timeout' and timeout['wall_s']<3 and timeout['returncode']<0
        oom = run_job('allocate','import time; b=bytearray(48*1024**2); time.sleep(10)',memory=32)
        assert oom['status']=='memory' and oom['peak_bytes']>32*2**20 and oom['returncode']<0
        crash = f"""import pathlib,os
marker = pathlib.Path({str(path.with_suffix('.marker'))!r})
if not marker.exists():
    marker.touch()
    os._exit(70)
"""
        assert run_job('interrupted',crash)['status']=='infrastructure'
        recovered = run_job('interrupted',crash)
        assert recovered['status']=='ok' and recovered['attempt']==2
        assert run_job('interrupted',crash)==recovered
        assert run_job('wait','import time; time.sleep(10)',.15)==timeout
        assert run_job('failure','raise SystemExit(2)')['status']=='failed'
        assert run_job('failure','raise SystemExit(2)')['attempt']==1
        with check.assertRaises(ValueError):
            run_job('interrupted','pass')
        log = json.loads(path.read_text())
        assert len(log)==5 and log[2]['digest']==log[3]['digest']
    print('PASS watchdog termination, retained crash history and immutable retry identity')
    from evaluation.paired_mar import success, comparison
    ref = {'x':[.5,.5]}
    good = dict(status='ok',rows=ref)
    bad = dict(status='timeout',rows=ref)
    assert success(good,ref)==1 and success(bad,ref)==0
    assert success(dict(good,rows={'x':[.51,.49]}),ref)
    assert not success(dict(good,rows={'x':[.52,.48]}),ref)
    for malformed in ({},{'x':[float('nan'),.2]},{'x':[.5,.6]},{'x':[.5,.5,0]}):
        assert not success(dict(good,rows=malformed),ref)
    for failure in ('memory','failed','limit','partial','timeout'):
        assert not success(dict(good,status=failure),ref)
    def fixture(i):
        return dict(id=str(i),model=str(i),family=str(i),reference=ref,
                    left=[good]*3+[bad]*2,right=[bad]*3+[good]*2)
    data = [fixture(i) for i in range(10)]
    data.append(dict(fixture(11),reference=None))
    small = comparison(data[:3])
    assert small['range']==[1,1] and small['interval'] is None
    assert comparison([dict(fixture(0),reference=None)])['effect'] is None
    assert comparison([dict(fixture(0),right=None)])['status']=='incomplete'
    with check.assertRaises(ValueError):
        comparison([fixture(0),fixture(0)])
    with check.assertRaises(ValueError):
        comparison([dict(fixture(0),left=[good])])
    try:
        import numpy
    except ImportError:
        return
    report = comparison(data)
    assert report['scheduled']==11 and report['referenced']==10
    assert report['unstable']==10 and report['missing']==['11']
    assert report['effect']==1 and report['interval']==[1,1]
    assert comparison([dict(r,right=r['left']) for r in data])['interval']==[0,0]
    data.append(dict(fixture(12),model='0',family='0',left=[bad]*5))
    result = comparison(data)
    assert result['effect']==.95 and result['clusters']==10
    grouped = comparison([dict(r,family='one') for r in data])
    assert grouped['clusters']==1 and grouped['interval'] is None
    assert result==comparison(data[::-1])
    assert result['interval'][0]<result['effect']<result['interval'][1]
    negative = comparison([dict(r,left=r['right'],right=r['left']) for r in data])
    for a,b in zip(result['interval'],negative['interval'][::-1]):
        check.assertAlmostEqual(a,-b)
    print('PASS missing references, failure denominators and paired family bootstrap')
