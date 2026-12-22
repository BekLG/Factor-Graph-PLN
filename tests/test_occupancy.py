"""Regression checks for the two separate UCI Occupancy protocols."""
from datetime import datetime, timedelta
from unittest import TestCase

from evaluation.catalog import ROOT


def run(execute):
    from evaluation.occupancy import Frame, clean, sequences, load
    check = TestCase()
    t = datetime(2015,2,2,1,0)
    def row(seconds, value=1., label=0):
        return Frame(t+timedelta(seconds=seconds),(value,)*5,label)
    sample = [row(0),row(59),row(120),row(240)]
    assert [len(x) for x in sequences(sample)] == [2,1,1]
    assert [len(x) for x in sequences(clean(sample,True))] == [3,1]
    assert clean([row(0),row(0)],False)==[row(0)]
    assert clean([row(0),row(0,2.),row(60)],False)==[row(60)]
    with check.assertRaises(ValueError):
        clean([row(59),row(60)],True)
    with check.assertRaises(ValueError):
        sequences([row(120),row(60)])
    cache = ROOT/'.datasets'
    if (cache/'occupancy+detection.zip').exists():
        parts = load(cache,True)
        assert [len(v) for v in parts['official'].values()]==[8143,2665,9752]
        chrono = parts['chronological']
        assert sum(map(len,chrono.values()))==20560
        assert chrono['development'][-1].time < chrono['validation'][0].time
        assert chrono['validation'][-1].time < chrono['held-out'][0].time
        assert len(sequences(chrono['development']))==3
    print('PASS Occupancy partitions, clock correction, duplicates and gaps')
    from evaluation.sensor_stream import origins, observe
    stream = [row(i*60,float(i),i%2) for i in range(18)]
    assert list(origins(stream,15)) == [(0,15),(1,16),(2,17)]
    assert list(origins(stream[:3]+stream[4:],5))[0] == (3,8)
    assert not list(origins([row(0),row(59),row(120),row(180),row(240),row(300)],5))
    assert len(list(origins(stream,0)))==18
    delayed = observe(stream,'delay',None,1)
    assert delayed[:2]==[(None,)*5]*2 and delayed[2]==stream[0].sensors
    assert observe(stream[:3]+stream[4:],'delay',None,1)[3]==(None,)*5
    assert observe(stream,'clean',None,1)==[f.sensors for f in stream]
    try:
        import numpy
    except ImportError:
        return
    for mode in ('missing','noise'):
        values = observe(stream,mode,(1.,)*5,123)
        assert values[:4]==observe(stream[:4],mode,(1.,)*5,123)
        assert values!=observe(stream,mode,(1.,)*5,124)
        assert values==observe([row(i*60,float(i),1-i%2) for i in range(18)],mode,(1.,)*5,123)
    assert any(None in v for v in observe(stream,'missing',None,123))
    print('PASS exact horizons and delayed, noisy and missing sensor cutoffs')
