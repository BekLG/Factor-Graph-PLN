"""Feature streams and exact, same-sequence forecast origin indices."""
from hashlib import sha256

from .occupancy import MINUTE, SENSORS, sequences
from .splits import write

HORIZONS = (0,5,15)
MODES = ('clean','delay','noise','missing')
DELAY = 2
MISSING = .2
NOISE = .1


def origins(rows,horizon):
    if horizon not in HORIZONS:
        raise ValueError('unknown horizon')
    offset = 0
    for segment in sequences(rows):
        positions = {r.time:offset+i for i,r in enumerate(segment)}
        for i,r in enumerate(segment):
            target = positions.get(r.time+horizon*MINUTE)
            if target is not None:
                yield offset+i,target
        offset += len(segment)


def seed(protocol,split,mode,rep):
    key = f'1977|occupancy|{protocol}/{split}|{rep}|{mode}'
    return int.from_bytes(sha256(key.encode()).digest()[:8],'big')


def observe(rows,mode,scale,random_seed):
    """All methods and horizons share an observation matrix with no labels."""
    if mode=='clean':
        return [r.sensors for r in rows]
    if mode=='delay':
        result = []
        for segment in sequences(rows):
            past = {}
            for r in segment:
                result.append(past.get(r.time-DELAY*MINUTE,(None,)*len(SENSORS)))
                past[r.time] = r.sensors
        return result
    from numpy.random import Generator, PCG64
    rng = Generator(PCG64(random_seed))
    shape = (len(rows),len(SENSORS))
    if mode=='missing':
        mask = rng.random(shape)<MISSING
        return [tuple(None if omit else v for v,omit in zip(r.sensors,m))
                for r,m in zip(rows,mask)]
    if mode=='noise':
        errors = rng.normal(size=shape)*scale*NOISE
        return [tuple(float(v+e) for v,e in zip(r.sensors,delta))
                for r,delta in zip(rows,errors)]
    raise ValueError('unknown sensor condition')


def manifest(partitions,output):
    counts, streams = {},{}
    for clock,protocols in partitions.items():
        counts[clock] = {}
        for name,parts in protocols.items():
            for split,rows in parts.items():
                key = name+'/'+split
                horizons = (0,) if name=='official' else HORIZONS
                counts[clock][key] = {str(h):sum(1 for _ in origins(rows,h)) for h in horizons}
                streams[key] = {mode:[seed(name,split,mode,i) for i in range(30)]
                                for mode in ('noise','missing')}
    write(output,'occupancy-origins.json',dict(counts=counts,seeds=streams,delay_minutes=DELAY,
          noise_training_sd=NOISE,missing_probability=MISSING,generator='PCG64'))
