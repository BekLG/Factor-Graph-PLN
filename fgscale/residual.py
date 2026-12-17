"""Incremental asynchronous inference. One queue entry per directed output."""
from collections import OrderedDict
from heapq import heapify, heappop, heappush
from math import log

from .sparse import LogGraph


class Residual(LogGraph):
    def __init__(self, factors):
        super().__init__(factors)
        self.visited = set()
        self.resets = self.fair_turns = self.turns = self.serial = 0
        self._prepare()

    def _prepare(self):
        self.pending = OrderedDict()
        self.heap = []
        self.inputs_by_edge = self.inputs()
        self.targets = {}
        self.dirty = set(range(len(self.groups)))

    def replace(self, fid, table, tag='Factor'):
        shape = [len(self.messages[e]) for e in self.groups[fid]]
        new = self.compile(tag, table, shape)
        old = self.tables[fid]
        self.tables[fid] = new
        if dict(old).keys() != dict(new).keys():
            self.resets += 1
            self.messages = [[-log(len(v))]*len(v) for v in self.messages]
            self._prepare()
        elif old != new:
            self.dirty.add(fid)

    def _enqueue(self, e, row):
        self.targets[e] = row
        self.serial += 1
        entry = (-self.delta(e,row), self.serial, e)
        self.pending[e] = entry  # Updating a key preserves its original FIFO position.
        heappush(self.heap, entry)
        if len(self.heap) > 3*len(self.edges):
            self.heap = list(self.pending.values())
            heapify(self.heap)

    def _refresh(self):
        for fid in sorted(self.dirty):
            self.visited.add(fid)
            for e,row in self.contract(fid,self.inputs_by_edge).items():
                self._enqueue(e,row)
        self.dirty.clear()

    def _top(self):
        while self.heap and self.pending.get(self.heap[0][2]) != self.heap[0]:
            heappop(self.heap)
        return self.heap[0] if self.heap else (0,0,None)

    def run(self, budget, tolerance, rate, fair_every):
        if budget < 0 or fair_every < 1 or not 0 < rate <= 1 or tolerance < 0:
            raise ValueError('invalid scheduler settings')
        self._refresh()
        for edge, target in self.targets.items():
            if edge not in self.pending and self.delta(edge,target) > tolerance:
                self._enqueue(edge,target)
        updates = 0
        while updates < budget:
            negative, _, e = self._top()
            if -negative <= tolerance:
                break
            self.turns += 1
            if self.turns % fair_every == 0:
                self.fair_turns += 1
                while self.pending:
                    oldest = next(iter(self.pending))
                    if -self.pending[oldest][0] > tolerance:
                        e = oldest
                        break
                    del self.pending[oldest]
            del self.pending[e]
            self.update(e,self.targets[e],rate)
            self._enqueue(e,self.targets[e])
            x = self.edges[e][1]
            for out,row in self.cavities(x).items():
                if out != e and self.inputs_by_edge[out] != row:
                    self.inputs_by_edge[out] = row
                    self.dirty.add(self.edges[out][0])
            self._refresh()
            updates += 1
        # Recheck cached targets, including edges skipped on earlier fair turns.
        residual = max((self.delta(e,v) for e,v in self.targets.items()),default=0)
        status = 'Converged' if residual <= tolerance else 'Limit'
        return ['Result',status,updates,residual,self.beliefs()]
