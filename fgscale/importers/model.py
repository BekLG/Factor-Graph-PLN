from dataclasses import dataclass
from functools import cached_property
from types import MappingProxyType
from typing import Optional, Tuple, Union


@dataclass(frozen=True)
class Variable:
    name: str
    states: Tuple[str, ...]

    def __post_init__(self):
        object.__setattr__(self, 'states', tuple(self.states))
        if not self.name or not self.states or len(set(self.states)) != len(self.states):
            raise ValueError(f'invalid domain for {self.name}')


@dataclass(frozen=True)
class Factor:
    source: str
    scope: Tuple[str, ...]
    values: Tuple[float, ...]
    child: Optional[str] = None

    def __post_init__(self):
        object.__setattr__(self, 'scope', tuple(self.scope))
        object.__setattr__(self, 'values', tuple(self.values))
        if not self.source or len(set(self.scope)) != len(self.scope):
            raise ValueError(f'invalid factor {self.source}')


@dataclass(frozen=True)
class SparseFactor:
    source: str
    scope: Tuple[str, ...]
    entries: Tuple[Tuple[Tuple[int, ...], float], ...]
    child: Optional[str] = None

    def __post_init__(self):
        object.__setattr__(self, 'scope', tuple(self.scope))
        object.__setattr__(self, 'entries', tuple((tuple(key),v) for key,v in self.entries))
        if not self.source or len(set(self.scope)) != len(self.scope):
            raise ValueError(f'invalid sparse factor {self.source}')


@dataclass(frozen=True)
class Model:
    source: str
    variables: Tuple[Variable, ...]
    factors: Tuple[Union[Factor, SparseFactor], ...]
    evidence: Tuple[Tuple[str, int], ...] = ()
    queries: Tuple[str, ...] = ()

    def __post_init__(self):
        for key in ('variables','factors','queries'):
            object.__setattr__(self, key, tuple(getattr(self,key)))
        object.__setattr__(self, 'evidence', tuple((x,i) for x,i in self.evidence))
        if not self.source or not self.variables or len(self.domains) != len(self.variables):
            raise ValueError('missing source or invalid variable identifiers')
        if len({f.source for f in self.factors}) != len(self.factors):
            raise ValueError('duplicate factor identifier')
        if any(x not in self.domains for f in self.factors for x in f.scope):
            raise ValueError('unknown variable in scope')
        if any(x not in self.domains for x in self.queries):
            raise ValueError('unknown query')
        from .validation import validate
        validate(self)

    @cached_property
    def domains(self):
        return MappingProxyType({v.name:v.states for v in self.variables})

    def shape(self, factor):
        return tuple(len(self.domains[x]) for x in factor.scope)

    @cached_property
    def symbols(self):
        # Never interpolate dataset labels into executable MeTTa.
        return MappingProxyType({v.name:f'X{i}' for i,v in enumerate(self.variables)})

    def project(self, layout='auto'):
        from .projection import project
        return project(self, layout)
