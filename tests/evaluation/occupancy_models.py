"""Training-only Occupancy parameters and label-blind predictions."""
from bisect import bisect_left
from math import prod

from .occupancy import MINUTE, sequences
from .sensor_stream import origins


def fit(rows):
    import numpy as np
    x = np.asarray([r.sensors for r in rows])
    y = np.asarray([r.label for r in rows])
    if set(y)!={0,1}:
        raise ValueError('both training classes required')
    transitions = [[1,1],[1,1]]
    for segment in sequences(rows):
        for a,b in zip(segment,segment[1:]):
            transitions[a.label][b.label] += 1
    cuts, emissions = [],[]
    for column in x.T:
        quartiles = np.quantile(column,[.25,.5,.75],method='inverted_cdf')
        thresholds = sorted(set(quartiles.tolist())-{float(column.max())})
        cuts.append(thresholds)
        bins = np.searchsorted(thresholds,column)
        likelihoods = []
        for state in (0,1):
            counts = np.bincount(bins[y==state],minlength=len(thresholds)+1)+1
            likelihoods.append((counts/counts.sum()).tolist())
        emissions.append(likelihoods)
    return dict(prevalence=float(y.mean()),transition=[v/sum((u,v)) for u,v in transitions],
                cuts=cuts,emissions=emissions,center=x.mean(axis=0).tolist(),
                scale=x.std(axis=0).tolist())


def advance(model,p,minutes):
    onset,persistence = model['transition']
    for _ in range(minutes):
        p = (1-p)*onset+p*persistence
    return p


def filters(model, rows, values, horizon, delay):
    if len(rows)!=len(values):
        raise ValueError('misaligned sensor stream')
    prevalence = model['prevalence']
    independent,filtered = [],[]
    age = 0
    for i,(r,sensors) in enumerate(zip(rows,values)):
        if not i or r.time-rows[i-1].time>MINUTE:
            age = 0
            p = prevalence
        if age<delay:
            # No frame from this sequence has arrived yet.
            independent.append(advance(model,prevalence,age+horizon))
            filtered.append(independent[-1])
        else:
            bins = [(j,bisect_left(model['cuts'][j],x)) for j,x in enumerate(sensors)
                    if x is not None]
            low,high = [prod(model['emissions'][j][s][k] for j,k in bins) for s in (0,1)]
            def update(prior):
                return prior*high / ((1-prior)*low+prior*high)
            p = update(advance(model,p,1) if age>delay else prevalence)
            independent.append(advance(model,update(prevalence),horizon+delay))
            filtered.append(advance(model,p,horizon+delay))
        age += 1
    return independent,filtered


def features(model,values):
    import numpy as np
    x = np.asarray(values,dtype=float)
    # Impute the training mean in missing columns, zero after standardization.
    return (np.where(np.isnan(x),model['center'],x)-model['center'])/np.where(
        np.asarray(model['scale'])>0,model['scale'],1.)


def regression(model,rows,values,horizon,c):
    from sklearn.linear_model import LogisticRegression
    pairs = list(origins(rows,horizon))
    if not pairs:
        raise ValueError('no training pairs at this horizon')
    x = features(model,values)[[i for i,_ in pairs]]
    y = [rows[j].label for _,j in pairs]
    result = LogisticRegression(C=c,solver='lbfgs',tol=1e-10,max_iter=500).fit(x,y)
    return dict(c=c,coef=result.coef_[0].tolist(),intercept=float(result.intercept_[0]))


def logistic(model,params,values):
    from scipy.special import expit
    return expit(features(model,values) @ params['coef'] + params['intercept']).tolist()


def predict(model,params,rows,values,horizon,delay):
    independent,filtered = filters(model,rows,values,horizon,delay)
    return dict(prevalence=[model['prevalence']]*len(rows),independent=independent,
                filtered=filtered,logistic=logistic(model,params,values))
