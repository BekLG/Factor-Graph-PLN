"""Bounded replay of binary frames and an independent applicable-trial Beta summary."""
from dataclasses import asdict, dataclass
from math import fsum, isfinite


class TooLate(ValueError):
    """Restore an older checkpoint before applying this correction."""


@dataclass
class Boundary:
    tick: int
    filtered: float
    trials: int
    weights: dict
    pruned_mass: float = 0
    max_step_error: float = 0

    def mean(self):
        return fsum(w*(.5+j)/(1+self.trials) for j,w in self.weights.items())


class Window:
    def __init__(self, width, cap, prior, persistence, onset):
        if not all(isinstance(v,int) for v in (width,cap)) or min(width, cap) < 1 or not all(0 <= v <= 1 for v in (prior,persistence,onset)):
            raise ValueError('invalid capacity or probability')
        self.width, self.cap = width, cap
        self.persistence, self.onset = persistence, onset
        self.boundary = Boundary(0,prior,0,{0:1.0})
        self.rows = {}

    def _advance(self, b, tick, rows):
        for t in sorted(k for k in rows if b.tick < k <= tick):
            _, lo, hi = rows[t]
            q = self._predict(b.filtered,t-b.tick)
            z = (1-q)*lo + q*hi
            if not z:
                raise ValueError('impossible frame')
            # Split each Beta by failure/success and coalesce equal counts.
            weights = {}
            for j,w in b.weights.items():
                p = (.5+j)/(1+b.trials)
                weights[j] = weights.get(j,0) + w*(1-p)*lo
                weights[j+1] = weights.get(j+1,0) + w*p*hi
            total = fsum(weights.values())
            if not total:
                raise ValueError('impossible trial')
            full = {j:w/total for j,w in weights.items() if w}
            b = Boundary(t,q*hi/z,b.trials+1,full,b.pruned_mass,b.max_step_error)
            if len(full) > self.cap:
                keep = sorted(full,key=lambda j:(-full[j],j))[:self.cap]
                mass = fsum(full[j] for j in keep)
                before = b.mean()
                retained = set(keep)
                b.pruned_mass += fsum(w for j,w in full.items() if j not in retained)
                b.weights = {j:full[j]/mass for j in keep}
                b.max_step_error = max(b.max_step_error,abs(before-b.mean()))
        return Boundary(tick,self._predict(b.filtered,tick-b.tick),b.trials,
                        b.weights,b.pruned_mass,b.max_step_error)

    def _predict(self, q, steps):
        # Closed form for gaps with no observations.
        slope = self.persistence-self.onset
        if steps == 0 or slope == 1:
            return q
        fixed = self.onset/(1-slope)
        return fixed + (q-fixed)*slope**steps

    def put(self, tick, revision, lo, hi):
        if not isinstance(tick,int) or not isinstance(revision,int):
            raise ValueError('integer ticks and revisions required')
        if tick <= self.boundary.tick:
            raise TooLate(tick)
        if not all(isfinite(v) and v >= 0 for v in (lo,hi)) or max(lo,hi) == 0:
            raise ValueError('invalid likelihood')
        row = (revision,lo,hi)
        old = self.rows.get(tick)
        if old and (old == row or old[0] > revision):
            return
        if old and old[0] == revision:
            raise ValueError('conflicting revision')
        rows = {**self.rows,tick:row}
        cutoff = max(self.boundary.tick,max(rows)-self.width)
        boundary = self._advance(self.boundary,cutoff,rows)
        self._advance(boundary,max(rows),rows)  # validate before publication
        self.boundary = boundary
        self.rows = {k:v for k,v in rows.items() if k > cutoff}

    def read(self):
        b = self._advance(self.boundary,max(self.rows,default=self.boundary.tick),self.rows)
        return dict(tick=b.tick, filtered=b.filtered, mean=b.mean(), components=len(b.weights),
                    pruned_mass=b.pruned_mass, max_step_error=b.max_step_error)

    def checkpoint(self):
        return dict(schema=1, settings=[self.width,self.cap,self.boundary.filtered,
                    self.persistence,self.onset], boundary=asdict(self.boundary),
                    rows=sorted(self.rows.items()))

    @classmethod
    def restore(cls, data):
        if data['schema'] != 1:
            raise ValueError('checkpoint schema')
        window = cls(*data['settings'])
        b = Boundary(**data['boundary'])
        b.weights = {int(k):v for k,v in b.weights.items()}
        if len(b.weights) > window.cap or len(data['rows']) > window.width:
            raise ValueError('checkpoint exceeds capacity')
        window.boundary = b
        for tick,row in data['rows']:
            window.put(tick,*row)
        return window
