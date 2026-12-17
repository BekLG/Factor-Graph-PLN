"""Log-space contractions over nonzero entries. No dense expansion of sparse inputs."""
from math import exp, fsum, inf, isfinite, log, log1p

from .indexed import Graph, Unsupported, dense, exclusions


def add(x, y):
    if x < y:
        x, y = y, x
    return x if y == -inf else x + log1p(exp(y-x))


def normalized(row):
    top = max(row)
    if top == -inf:
        raise Unsupported('no supported state')
    offset = log(fsum(exp(x-top) for x in row))
    return [x-top-offset for x in row]


class LogGraph(Graph):
    def __init__(self, factors):
        super().__init__(factors)
        self.messages = [[-log(len(row))]*len(row) for row in self.messages]

    @staticmethod
    def compile(tag, table, shape):
        if tag not in ('Sparse','Factor'):
            raise ValueError('unknown factor type')
        entries = table if tag == 'Sparse' else dense(table, shape)
        values = {}
        for indices, w in entries:
            key = tuple(map(int, indices))
            if (len(key) != len(shape) or key != tuple(indices) or key in values
                    or any(not 0 <= s < n for s,n in zip(key,shape))
                    or not isfinite(w) or w < 0):
                raise ValueError('invalid coordinate or weight')
            values[key] = w
        return [(key, log(w)) for key,w in values.items() if w]

    def cavities(self, x):
        edges = self.adj[x]
        columns = zip(*(self.messages[e] for e in edges))
        rows = zip(*(exclusions(col, True) for col in columns))
        return {e: normalized(row) for e,row in zip(edges,rows)}

    def inputs(self):
        return {e: v for x in self.adj for e,v in self.cavities(x).items()}

    def contract(self, fid, inputs):
        edges = self.groups[fid]
        rows = [[-inf]*len(inputs[e]) for e in edges]
        for states, w in self.tables[fid]:
            self.reads += 1
            terms = exclusions([inputs[e][s] for e,s in zip(edges,states)], True)
            for row,s,t in zip(rows,states,terms):
                row[s] = add(row[s], w+t)
        return {e: normalized(row) for e,row in zip(edges,rows)}

    def update(self, e, row, rate):
        if rate == 1:
            self.messages[e] = row
        else:
            a, b = log1p(-rate), log(rate)
            self.messages[e] = [add(a+x,b+y) for x,y in zip(self.messages[e],row)]

    def delta(self, e, row):
        return fsum(abs(exp(x)-exp(y)) for x,y in zip(self.messages[e],row))

    def sweep(self, rate):
        inputs = self.inputs()
        residual = 0
        for fid in range(len(self.groups)):
            for e,row in self.contract(fid,inputs).items():
                residual = max(residual, self.delta(e,row))
                self.update(e,row,rate)
        return residual

    def beliefs(self):
        result = []
        for x,edges in self.adj.items():
            row = [fsum(col) for col in zip(*(self.messages[e] for e in edges))]
            result.append(['Belief',x,list(map(exp,normalized(row)))])
        return result
