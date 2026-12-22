"""Independent random streams for simulated second-order controls."""
from hashlib import sha256

COUNTS = (2,10,100)


def seed(model, replicate, purpose):
    key = f'1977|uncertainty|{model}|{replicate}|{purpose}'
    return int.from_bytes(sha256(key.encode()).digest()[:8], 'big')


def stream(model, replicate, purpose):
    from numpy.random import Generator, PCG64
    return Generator(PCG64(seed(model,replicate,purpose)))


def fixed(n):
    """A deterministic balanced batch, excluded from calibration."""
    if n<=0 or n%2:
        raise ValueError('balanced evidence requires a positive even count')
    return [0,1]*(n//2)


def batch(n, model, replicate, theta=None):
    if n<=0:
        raise ValueError('empty evidence batch')
    if theta is None:
        theta = float(stream(model,replicate,'parameter').beta(.5,.5))
    if not 0<=theta<=1:
        raise ValueError('invalid Bernoulli parameter')
    xs = stream(model,replicate,'evidence').binomial(1,theta,n).tolist()
    y = int(stream(model,replicate,'prediction').binomial(1,theta))
    return dict(theta=theta, observations=xs, future=y)
