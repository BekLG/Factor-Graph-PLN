"""Bounded numerical checks for the 2014 tuning data only."""
from heapq import heapify, heappop, heappush
from math import fsum, prod

import numpy as np

LIMIT = 4_000_000


class Budget(Exception):
    """Planning stopped before allocating the dense elimination tables."""


def plan(model, limit):
    observed = dict(model.evidence)
    adj = {x:set() for x in model.domains if x not in observed}
    for factor in model.factors:
        scope = set(factor.scope) - observed.keys()
        for x in scope:
            adj[x].update(scope - {x})
    ids = {x:i for i,x in enumerate(model.domains)}
    queue = [(len(v),ids[x],x) for x,v in adj.items()]
    heapify(queue)
    order = []
    cells = 0
    while adj:
        degree, _, x = heappop(queue)
        if x not in adj or degree != len(adj[x]):
            continue
        neighbors = adj.pop(x)
        cells += len(model.domains[x])*prod(len(model.domains[y]) for y in neighbors)
        if cells > limit:
            raise Budget(f'min-degree cumulative table entries exceed {limit}')
        order.append(x)
        for y in neighbors:
            adj[y].remove(x)
            adj[y].update(neighbors - {y})
            heappush(queue, (len(adj[y]),ids[y],y))
    return order


def solve(model, limit=LIMIT):
    """Log-space elimination followed by reconstruction from conditional tables."""
    order = plan(model, limit)
    rank = {x:i for i,x in enumerate(order)}
    buckets = {x:[] for x in order}
    constants = []
    observed = dict(model.evidence)

    def send(scope, values):
        if scope:
            buckets[scope[0]].append((scope, values))
        else:
            constants.append(float(values))

    for f in model.factors:
        indices = tuple(observed.get(x, slice(None)) for x in f.scope)
        raw = np.asarray(f.values).reshape(model.shape(f))[indices]
        free = [x for x in f.scope if x not in observed]
        scope = tuple(sorted(free, key=rank.get))
        with np.errstate(divide='ignore'):
            send(scope, np.log(raw).transpose(tuple(free.index(x) for x in scope)))

    cliques = {}
    for x in order:
        terms = buckets.pop(x)
        axes = {x}.union(*(s for s,_ in terms))
        scope = tuple(sorted(axes, key=rank.get))
        shape = tuple(len(model.domains[y]) for y in scope)
        joint = np.zeros(shape)
        for s, values in terms:
            joint += values.reshape(tuple(n if y in s else 1 for n,y in zip(shape,scope)))
        message = np.logaddexp.reduce(joint, axis=0)
        send(scope[1:], message)
        # Unreachable separator assignments retain zero conditional support.
        np.subtract(joint, message, out=joint, where=np.isfinite(message))
        cliques[x] = scope, np.exp(joint, out=joint)

    ln_z = fsum(constants)
    if ln_z == -np.inf:
        return ln_z, None, order
    result = {}
    for x in reversed(order):
        scope, table = cliques[x]
        if len(scope) > 1:
            parent, belief = cliques[scope[1]]
            drop = tuple(i for i,y in enumerate(parent) if y not in scope[1:])
            table *= belief.sum(axis=drop)
        row = table.sum(axis=tuple(range(1,table.ndim)))
        result[x] = tuple(map(float, row/row.sum()))
    return ln_z, result, order


def crosscheck(archive, member, order, ln_z, rows):
    """Independently parse the files and leave the final variable uneliminated."""
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from pygms import GraphModel
    from pygms.filetypes import readUai, readEvidence14

    with TemporaryDirectory() as directory:
        path = Path(directory)/'input.uai'
        path.write_bytes(archive.read(member))
        evidence = path.with_suffix('.uai.evid')
        evidence.write_bytes(archive.read(member+'.evid'))
        graph = GraphModel(readUai(str(path)))
        obs = readEvidence14(str(evidence))
    with np.errstate(divide='ignore'):
        graph.toLog()
        graph.condition(obs)
        graph.eliminate(list(obs)+list(map(int,order[:-1])), 'lse')
        weights = graph.joint().table.ravel()
    reference = float(np.logaddexp.reduce(weights))
    if reference == ln_z == -np.inf:
        return dict(status='impossible-evidence', reason='zero mass, posterior undefined')
    error = abs(ln_z-reference)
    if not error <= 1e-8:
        raise ValueError(f'{member}: ln Z disagreement {error}')
    info = dict(status='checked', ln_z=ln_z, ln_z_error=error)
    if order:
        x = order[-1]
        delta = float(np.max(np.abs(np.exp(weights-reference)-rows[x])))
        if not delta <= 1e-8:
            raise ValueError(f'{member}: marginal disagreement {delta}')
        info.update(variable=x, max_state_error=delta)
    return info


def validate(request, archive, row):
    if (row['split'] != 'development' or row['file'] != f'Tuning-{request.task}.zip'
            or request.model.source != row['id'] or row['status'] != 'include'):
        raise ValueError('only included tuning models may be solved')
    try:
        z, p, order = solve(request.model)
    except Budget as exc:
        return dict(status='budget', reason=str(exc))
    result = crosscheck(archive, row['member'], order, z, p)
    if p is not None:
        if request.task == 'MAR':
            decoded = request.read(request.write(p))
            if any(decoded[x] != p[x] for x in request.targets):
                raise ValueError('MAR round trip changed a marginal')
            result.update(distributions=len(decoded), unobserved=len(p))
        else:
            if abs(request.read(request.write(z))-z) > 1e-8:
                raise ValueError('PR log conversion mismatch')
            result.update(source_base=10)
    return result
