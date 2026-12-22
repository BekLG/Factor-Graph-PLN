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
    score_checks(check,row)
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
    from evaluation.occupancy_models import fit, filters, advance, regression, predict
    train = [row(0,0),row(60,0),row(120,1,1),row(180,1,1)]
    model = fit(train)
    assert model['prevalence']==.5
    assert model['transition']==[.5,2/3]
    assert model['cuts'][0]==[0.]
    assert model['emissions'][0]==[[.75,.25],[.25,.75]]
    masked = (None,)*5
    values = [(1.,None,None,None,None),masked,masked]
    frames = [row(0),row(60),row(240)]
    plain,filtered = filters(model,frames,values,0,0)
    assert plain==[.75,.5,.5]
    assert filtered==[.75,.625,.5]
    check.assertAlmostEqual(advance(model,.75,2),.5+.625/6)
    delayed = filters(model,stream[:3],[masked,masked,values[0]],0,2)
    check.assertAlmostEqual(delayed[1][-1],advance(model,.75,2))
    if execute:
        from test_elimination import evaluate
        initial,next_step = evaluate(execute,'(FG.condition 0.5 (Pair 0.25 0.75))',
            '(FG.filter 0.75 ((Step 0.6666666666666666 0.5 1 1)))')
        assert [initial,next_step]==filtered[:2]
    try:
        import sklearn
    except ImportError:
        return
    fit_logit = regression(model,train,observe(train,'clean',None,0),0,.1)
    predictions = predict(model,fit_logit,frames,values,0,0)
    assert predictions['logistic'][0]>.5
    assert predictions['prevalence']==[.5]*3
    assert predictions['filtered']==filtered and predictions['independent']==plain
    assert predictions==predict(model,fit_logit,[row(0,2,1),row(60,2,1),row(240,2,1)],values,0,0)
    print('PASS training-only likelihoods, logistic, gap reset and PeTTa filtering')
    from evaluation.occupancy_pilot import select_c, partitions
    assert select_c({10:.2,1:.2,.1:.3})==1
    if (cache/'occupancy+detection.zip').exists():
        official,chrono = partitions(parts)
        a,b = official
        assert a[-1].time.date()<b[0].time.date()
        assert a+b == parts['official']['datatraining.txt']
        assert chrono == (parts['chronological']['development'],parts['chronological']['validation'])
        assert all(f.time.date().day<15 for f in chrono[1])
        if execute:
            check_filter(execute,chrono,check)


def score_checks(check,row):
    from evaluation.occupancy_scores import score
    from math import log
    result = score([row(0),row(60,1.,1),row(120)],[(0,0),(1,1),(2,2)],
                   {'first':[.25,.75,.9],'second':[.1,.8,None]})
    assert result['eligible']==3 and result['common']==2
    assert result['positives']==1 and result['negatives']==1
    a,b = result['methods'].values()
    check.assertAlmostEqual(a['brier'],.0625)
    check.assertAlmostEqual(a['nll'],-log(.75))
    check.assertAlmostEqual(a['ece'],.25)
    check.assertAlmostEqual(a['predictive_variance'],.1875)
    check.assertAlmostEqual(b['missing_rate'],1/3)
    assert sum(v['count'] for v in a['bins'])==2
    assert score([row(0)],[(0,0)],{'m':[None]})['methods']['m']['brier'] is None
    assert score([row(0)],[(0,0)],{'m':[1.]})['methods']['m']['nll']>27
    with check.assertRaises(ValueError):
        score([row(0)],[(0,0)],{'m':[1.1]})
    print('PASS common-origin Brier, log loss, calibration and predictive variance')


def check_filter(execute,chrono,check):
    """Independently construct native likelihood steps for a real validation prefix."""
    from math import prod
    from evaluation.occupancy_models import fit,filters
    from test_elimination import evaluate
    train,validation = chrono
    m = fit(train)
    observations = validation[:32]
    onset,persistence = m['transition']
    steps = []
    for i,frame in enumerate(observations):
        bins = [sum(x>cut for cut in cuts) for x,cuts in zip(frame.sensors,m['cuts'])]
        a,b = [prod(table[s][k] for table,k in zip(m['emissions'],bins)) for s in (0,1)]
        # An identity transition initializes the first frame at prevalence.
        steps.append(f'(Step {persistence if i else 1} {onset if i else 0} {a:.24f} {b:.24f})')
    for h in (0,5,15):
        rollout = steps+[f'(Step {persistence} {onset} 1 1)']*h
        expr = f"(FG.filter {m['prevalence']} ({' '.join(rollout)}))"
        actual, = evaluate(execute,expr)
        expected = filters(m,observations,[r.sensors for r in observations],h,0)[1][-1]
        check.assertAlmostEqual(actual,expected,places=11)
    print('PASS PeTTa real validation prefix at 0, 5 and 15 minutes')
