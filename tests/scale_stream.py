from validation import compare


def run(execute):
    from fgscale.stream import Window, TooLate
    import json
    # One observation per tick. Delay the odd ticks within the replay horizon.
    stream = Window(8, 6, .488, .8, .1)
    ordered = Window(8, 6, .488, .8, .1)
    for i in range(1,2001,2):
        for t in (i,i+1):
            ordered.put(t,1,.1,.9)
        for t in (i+1,i):
            stream.put(t,1,.1,.9)
        if i == 999:
            stream = Window.restore(json.loads(json.dumps(stream.checkpoint())))
    compare(stream.read(),ordered.read(),'bounded replay')
    assert len(stream.rows) == 8 and len(stream.boundary.weights) <= 6
    before = stream.read()
    stream.put(2000,1,.1,.9)
    compare(before,stream.read(),'retry')
    stream.put(2000,2,.9,.1)
    ordered.put(2000,2,.9,.1)
    compare(stream.read(),ordered.read(),'correction')
    try:
        stream.put(1,2,.9,.1)
    except TooLate:
        pass
    else:
        raise AssertionError('evicted frame must request wider replay')
    exact = Window(4,64,.488,.8,.1)
    small = Window(4,3,.488,.8,.1)
    for t in range(1,31):
        for target in (exact,small):
            target.put(t,1,.2,.8)
    assert small.read()['pruned_mass'] > 0
    assert exact.read()['pruned_mass'] == 0
    from test_elimination import evaluate
    rows = ' '.join(f'(Row {i} {i} 1 {i+1} (Sensor 0.2 0.8))' for i in range(30))
    mean, = evaluate(execute, f'(FG.mean (FG.posterior (FG.trace (FG.new (Predict Lab A B 1) 0.5 0.5 0.02) ({rows}))))')
    compare(exact.read()['mean'],mean,'native Beta parity')
    error = abs(mean-small.read()['mean'])
    assert 0 < error < .05
    print(f'PASS 2000 ticks, 8 retained, 30-trial Beta mean error at cap 3: {error:.8f}')
