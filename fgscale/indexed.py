"""Indexed, synchronous sum-product on finite MeTTa factors."""
from math import fsum, isfinite


class Unsupported(ValueError):
    """No locally supported state."""


def normalize(row):
    total = fsum(row)
    if not total:
        raise Unsupported('zero message')
    return [v / total for v in row]


def exclusions(values, log_space=False):
    """Products with one operand omitted, including zero-valued operands."""
    result = []
    prefix = 0.0 if log_space else 1.0
    for value in values:
        result.append(prefix)
        prefix = prefix + value if log_space else prefix * value
    suffix = 0.0 if log_space else 1.0
    for i in reversed(range(len(values))):
        result[i] = result[i] + suffix if log_space else result[i] * suffix
        suffix = suffix + values[i] if log_space else suffix * values[i]
    return result


def dense(table, shape, index=()):
    if not shape:
        if not isfinite(table) or table < 0:
            raise ValueError('invalid potential')
        yield index, table
        return
    if len(table) != shape[0]:
        raise ValueError('factor shape')
    for i, subtable in enumerate(table):
        yield from dense(subtable, shape[1:], index+(i,))


class Graph:
    def __init__(self, factors):
        self.sizes, self.adj, self.edges = {}, {}, []
        self.groups, self.tables, self.messages = [], [], []
        self.reads = 0
        for fid, (tag, axes, table) in enumerate(factors):
            if not axes or len(dict(axes)) != len(axes):
                raise ValueError('invalid scope')
            edges = []
            for x, size in axes:
                n = int(size)
                if n <= 0 or n != size or self.sizes.setdefault(x, n) != n:
                    raise ValueError('inconsistent domain')
                edge = len(self.edges)
                self.edges.append((fid, x))
                self.adj.setdefault(x, []).append(edge)
                edges.append(edge)
                self.messages.append([1/n]*n)
            self.groups.append(edges)
            self.tables.append(self.compile(tag, table, [int(n) for _, n in axes]))

    @staticmethod
    def compile(tag, table, shape):
        if tag != 'Factor':
            raise ValueError('expected dense factor')
        return list(dense(table, shape))

    def inputs(self):
        cavities = {}
        for x, edges in self.adj.items():
            rows = [exclusions([self.messages[e][i] for e in edges])
                    for i in range(self.sizes[x])]
            for edge, row in zip(edges, zip(*rows)):
                cavities[edge] = normalize(row)
        return cavities

    def contract(self, fid, inputs):
        edges = self.groups[fid]
        output = [[0.0]*len(inputs[e]) for e in edges]
        for states, weight in self.tables[fid]:
            self.reads += 1
            terms = exclusions([inputs[e][s] for e, s in zip(edges, states)])
            for row, state, term in zip(output, states, terms):
                row[state] += weight * term
        return {e: normalize(row) for e, row in zip(edges, output)}

    def sweep(self, rate):
        inputs = self.inputs()
        residual = 0
        for fid in range(len(self.groups)):
            for e, raw in self.contract(fid, inputs).items():
                old = self.messages[e]
                residual = max(residual, fsum(abs(a-b) for a,b in zip(raw,old)))
                self.messages[e] = [(1-rate)*a + rate*b for a,b in zip(old,raw)]
        return residual

    def beliefs(self):
        rows = []
        for x, edges in self.adj.items():
            row = [1.0]*self.sizes[x]
            for e in edges:
                row = normalize([a*b for a,b in zip(row,self.messages[e])])
            rows.append(['Belief', x, row])
        return rows

    def solve(self, limit=150, tolerance=1e-9, rate=.8):
        if limit < 1 or tolerance < 0 or not 0 < rate <= 1:
            raise ValueError('invalid BP settings')
        for k in range(1, limit+1):
            residual = self.sweep(rate)
            if residual <= tolerance:
                break
        status = 'Converged' if residual <= tolerance else 'Limit'
        return ['Result', status, k, residual, self.beliefs()]
