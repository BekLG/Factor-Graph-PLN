"""Independent conversions to isolated reference solver processes."""
from importlib.util import find_spec
from importlib.metadata import version
from itertools import product
import json
from math import fsum, isfinite, log, prod
from pathlib import Path
import subprocess
import sys

from fgscale.importers import SparseFactor
from .catalog import ROOT

BINARY = ROOT/'.venv/libdai-build/jtree'
WORKER = Path(__file__).with_name('pgmpy_worker.py')


def available(engine):
    if engine == 'libdai':
        return BINARY.is_file() and BINARY.with_name('revision').is_file()
    if engine == 'pgmpy':
        return find_spec('pgmpy') is not None
    raise ValueError('unknown reference engine')


def convert(model):
    tables = []
    constant = 0.
    seen = set()
    for factor in model.factors:
        shape = model.shape(factor)
        if prod(shape) > 4_000_000:
            raise ValueError('external dense input exceeds table limit')
        if isinstance(factor, SparseFactor):
            items = dict(factor.entries)
            values = [items.get(k,0.) for k in product(*(range(n) for n in shape))]
        else:
            values = factor.values
        if not any(values):
            raise ValueError('zero factor support')
        if shape:
            tables.append((factor.scope, shape, values))
            seen.update(factor.scope)
        else:
            constant += log(values[0])
    obs = dict(model.evidence)
    for x,states in model.domains.items():
        n = len(states)
        if x in obs or x not in seen:
            tables.append(((x,), (n,), [float(x not in obs or i==obs[x]) for i in range(n)]))
    return tables, constant


def dai_input(names, tables):
    ids = {x:i for i,x in enumerate(names)}
    yield str(len(tables))
    for scope, shape, values in tables:
        yield str(len(scope))
        for x,n in zip(scope,shape):
            yield f'{ids[x]} {n}'
        yield str(len(values))
        yield ' '.join(map(str,values))


def external(engine, model, timeout=1800):
    info = dict(source=engine, precision='float64', version=None,
                conversion='ordered dense potentials and unary evidence')
    if not available(engine):
        return dict(info,status='unknown',reason='adapter unavailable')
    names = list(model.domains)
    try:
        info['version'] = (version('pgmpy') if engine=='pgmpy'
                           else BINARY.with_name('revision').read_text().strip())
        tables, constant = convert(model)
        if engine=='pgmpy':
            cmd = [sys.executable, str(WORKER)]
            payload = json.dumps(dict(names=names,tables=tables))
        else:
            cmd = [str(BINARY)]
            payload = '\n'.join(dai_input(names,tables))+'\n'
        result = subprocess.run(cmd, input=payload, text=True, capture_output=True, timeout=timeout)
        if result.returncode:
            raise ValueError(result.stderr.strip().splitlines()[-1] if result.stderr.strip()
                             else f'worker exit {result.returncode}')
        if engine=='pgmpy':
            z, rows = None, json.loads(result.stdout)
        else:
            first, *lines = result.stdout.splitlines()
            z = float(first)+constant
            if not isfinite(z):
                raise ValueError('invalid junction tree normalizer')
            rows = {}
            for line in lines:
                idx, *values = line.split()
                rows[names[int(idx)]] = list(map(float,values))
        if set(rows)!=set(names):
            raise ValueError('incomplete marginals')
        for x,row in rows.items():
            if (len(row)!=len(model.domains[x]) or any(not 0<=p<=1 for p in row)
                    or abs(fsum(row)-1)>1e-8):
                raise ValueError(f'invalid distribution for {x}')
        if any(abs(rows[x][i]-1)>1e-8 for x,i in model.evidence):
            raise ValueError('evidence mismatch')
        return dict(info,status='exact',rows=rows,ln_z=z)
    except subprocess.TimeoutExpired:
        return dict(info,status='unknown',reason='timeout')
    except (ValueError, OSError, IndexError) as exc:
        return dict(info,status='unknown',reason=str(exc))
