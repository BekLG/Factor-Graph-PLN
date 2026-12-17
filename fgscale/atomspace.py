"""Single-writer adapter for a dedicated Hyperon space with explicit dependencies."""
from collections import defaultdict
from copy import deepcopy
from dataclasses import dataclass


class Stale(ValueError):
    pass


@dataclass(frozen=True)
class Record:
    value: object
    revision: int
    dependencies: tuple
    model: str


class Store:
    def __init__(self, space, model):
        self.space = space
        self.model = model
        self.epoch = 0
        self.records = {}
        self.versions = {}
        self.reverse = defaultdict(set)
        self.by_event = defaultdict(set)
        self.models = {model}

    @staticmethod
    def atom(key, record):
        from hyperon import E, S, ValueAtom

        def encode(value):
            if isinstance(value, (list,tuple)):
                return E(*(encode(v) for v in value))
            return ValueAtom(value)

        return E(S(key[0]), encode(key[1]), encode(record.value), encode(record.revision),
                 encode(record.model), encode(record.dependencies))

    def _attach(self, key, record):
        if key[0] != 'Cache':
            self.space.add_atom(self.atom(key,record))
        self.records[key] = record
        self.versions[key] = record.revision
        for parent in record.dependencies:
            self.reverse[parent].add(key)
        if key[0] == 'Event':
            predicate, _, context, tick = record.value
            self.by_event[predicate,context,tick].add(key)

    def _invalidate(self, keys):
        stack = list(keys)
        while stack:
            key = stack.pop()
            stack.extend(self.reverse.pop(key, ()))
            record = self.records.pop(key,None)
            if record is None:
                continue
            if key[0] != 'Cache':
                self.space.remove_atom(self.atom(key,record))
            for parent in record.dependencies:
                self.reverse[parent].discard(key)
            if key[0] == 'Event':
                predicate, _, context, tick = record.value
                self.by_event[predicate,context,tick].discard(key)

    def _put(self, kind, name, value, revision, parents):
        key = (kind,name)
        record = Record(deepcopy(value),revision,tuple(parents),self.model)
        if self.records.get(key) == record:
            return key
        if revision <= self.versions.get(key,-1):
            raise Stale(key)
        for parent in record.dependencies:
            if parent[0] != 'Parameter' and parent not in self.records:
                raise Stale(parent)
        # A replacement must never depend on its own downstream results.
        todo, seen = list(record.dependencies), set()
        while todo:
            dep = todo.pop()
            if dep == key:
                raise ValueError('dependency cycle')
            if dep not in seen and dep in self.records:
                seen.add(dep)
                todo.extend(self.records[dep].dependencies)
        self._invalidate([key])
        self._attach(key,record)
        self.epoch += 1
        return key

    def event(self, name, value, revision):
        if len(value) != 4:
            raise ValueError('expected predicate, arguments, context, tick')
        return self._put('Event',name,value,revision,())

    def observation(self, name, value, revision, events):
        return self._put('Observation',name,value,revision,events)

    def factor(self, name, value, revision, parents, parameters):
        deps = list(parents) + [('Parameter',p) for p in parameters]
        return self._put('Factor',name,value,revision,deps)

    def proof(self, name, value, revision, parents):
        return self._put('Proof',name,value,revision,parents)

    def belief(self, name, value, revision, parents):
        return self._put('Belief',name,value,revision,parents)

    def lookup(self, kind, name):
        record = self.records.get((kind,name))
        return deepcopy(record.value) if record else None

    def events(self, predicate, context, tick):
        return [self.lookup(*key) for key in self.by_event.get((predicate,context,tick),())]

    def cache(self, name, value, parents):
        return self._put('Cache',name,value,self.epoch+1,parents)

    def cached(self, name):
        return self.lookup('Cache',name)

    def publish(self, model, changed):
        if model in self.models:
            raise Stale(model)
        self._invalidate([('Parameter',p) for p in changed])
        self.model = model
        self.models.add(model)
        self.epoch += 1

    def checkpoint(self):
        return deepcopy((self.epoch,self.model,self.records,self.versions,self.models))

    def restore(self, checkpoint):
        epoch, model, records, versions, models = deepcopy(checkpoint)
        if epoch < self.epoch or model != self.model:
            raise Stale(model)
        self._invalidate(list(self.records))
        self.epoch, self.versions, self.models = epoch, versions, models
        for key,record in records.items():
            self._attach(key,record)
