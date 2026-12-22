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
