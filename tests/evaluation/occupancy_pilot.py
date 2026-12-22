"""Development only. Official test files and the last calendar block stay sealed."""
from importlib.metadata import version
from statistics import mean

from .occupancy import load
from .occupancy_models import fit, logistic, predict, regression
from .sensor_stream import DELAY, HORIZONS, MODES, observe, origins, seed
from .splits import write


def partitions(parts):
    train = parts['official']['datatraining.txt']
    # The official protocol provides no validation file. Keep its last two days
    # inside the training file as a development selection block.
    boundary = sorted({x.time.date() for x in train})[-2]
    inner = [x for x in train if x.time.date()<boundary]
    validation = train[len(inner):]
    chrono = parts['chronological']
    return (inner,validation),(chrono['development'],chrono['validation'])


def select_c(losses):
    return min(losses,key=lambda c:(losses[c],c))


def tune(model,train,validation,horizon,mode,pairs):
    x = observe(train,mode,model['scale'],0)
    v = observe(validation,mode,model['scale'],0)
    candidates,losses = {},{}
    for c in (.1,1,10):
        params = regression(model,train,x,horizon,c)
        forecasts = logistic(model,params,v)
        losses[c] = mean((forecasts[i]-validation[j].label)**2 for i,j in pairs)
        candidates[c] = params
    return dict(selected=candidates[select_c(losses)],validation_brier=losses)


def pilot(cache,output):
    report, forecasts = {},{}
    for clock in ('raw','aligned'):
        parts = load(cache,clock=='aligned')
        official,chronological = partitions(parts)
        for name,(train,valid) in [('official',official),('chronological',chronological)]:
            key = clock+'/'+name
            model = fit(train)
            info = dict(model=model,train_end=str(train[-1].time),validation_start=str(valid[0].time),
                        validation_end=str(valid[-1].time),logistic={})
            report[key] = info
            if name=='official':
                info['refit'] = fit(train+valid)
                info['refit']['logistic'] = {}
            for horizon in ((0,) if name=='official' else HORIZONS):
                pairs = list(origins(valid,horizon))
                if not pairs:
                    info['logistic'][str(horizon)] = dict(reason='no exact same-sequence targets')
                    continue
                settings = {}
                # Stress conditions apply only to the aligned prospective pilot.
                modes = MODES if key=='aligned/chronological' else ('clean',)
                for mode in modes:
                    condition = 'delay' if mode=='delay' else 'clean'
                    if condition not in settings:
                        settings[condition] = tune(model,train,valid,horizon,condition,pairs)
                    params = settings[condition]['selected']
                    observations = observe(valid,mode,model['scale'],seed(name,'validation',mode,0))
                    pred = predict(model,params,valid,observations,horizon,DELAY if mode=='delay' else 0)
                    forecasts[f'{key}/{horizon}/{mode}'] = (valid,pairs,pred)
                    if name=='official':
                        info['refit']['logistic'][str(horizon)] = regression(
                            info['refit'],train+valid,observe(train+valid,'clean',None,0),horizon,params['c'])
                info['logistic'][str(horizon)] = settings
    write(output,'occupancy-models.json',dict(protocols=report,
          versions={p:version(p) for p in ('numpy','scipy','scikit-learn')}))
    return forecasts
