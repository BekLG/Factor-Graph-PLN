"""Discrete BIF and UAI model readers. Never evaluate source expressions."""
import re
from itertools import product
from .validation import weight
from .model import Factor, Model, Variable


def _names(text):
    parts = tuple(s.strip() for s in text.split(','))
    if not all(re.fullmatch(r'[\w.+-]+', s) for s in parts):
        raise ValueError(f'unsupported name or label in {text}')
    return parts


def bif(text, source):
    """Read discrete BIF declarations and explicit labeled rows or flat tables."""
    text = re.sub(r'//[^\n]*|/\*.*?\*/', '', text, flags=re.S)
    text = re.sub(r'^\s*network\s+[\w.-]+\s*\{\s*\}', '', text, count=1)
    variables, factors = [], []
    declarations = re.compile(
        r'variable\s+([\w.-]+)\s*\{\s*type\s+discrete\s*\[\s*(\d+)\s*\]'
        r'\s*\{([^{}]+)\}\s*;\s*\}')
    for name, count, body in declarations.findall(text):
        states = _names(body)
        if len(states) != int(count):
            raise ValueError(f'{name}: domain size mismatch')
        variables.append(Variable(name, states))
    domains = {v.name:v.states for v in variables}
    blocks = re.compile(r'probability\s*\(([^()]*)\)\s*\{([^{}]*)\}')
    if blocks.sub('', declarations.sub('', text)).strip():
        raise ValueError('unrecognized BIF declaration')
    for header, body in blocks.findall(text):
        child, sep, names = header.partition('|')
        child = child.strip()
        parents = _names(names) if sep else ()
        scope = parents + (child,)
        if any(x not in domains for x in scope):
            raise ValueError(f'unknown variable in {header}')
        if not body.strip().endswith(';'):
            raise ValueError('unterminated probability row')
        lines = body.strip()[:-1].split(';')
        flat = re.fullmatch(r'\s*table\s+([^;]+)', lines[0])
        if flat and len(lines)==1:
            values = tuple(map(weight, _names(flat[1])))
        else:
            rows = {}
            for line in lines:
                match = re.fullmatch(r'\s*\(([^()]*)\)\s*(.*)',line,re.S)
                if not match:
                    raise ValueError(f'bad conditional row for {child}')
                key = _names(match[1])
                row = tuple(map(weight,_names(match[2])))
                if key in rows or len(row)!=len(domains[child]):
                    raise ValueError(f'duplicate or malformed row for {child}')
                rows[key] = row
            values = []
            for key in product(*(domains[x] for x in parents)):
                if key not in rows:
                    raise ValueError(f'missing row {child} {key}')
                values.extend(rows.pop(key))
            if rows:
                raise ValueError(f'extra row for {child}')
        factors.append(Factor(child,scope,values,child))
    if {f.child for f in factors} != set(domains):
        raise ValueError('missing CPT')
    return Model(source,variables,factors)


def uai(text, source, evidence='0'):
    """Read MARKOV/BAYES and a single UAI evidence assignment."""
    tokens = iter(text.split())
    try:
        kind = next(tokens)
        if kind not in ('MARKOV','BAYES'):
            raise ValueError('unknown UAI model type')
        n = int(next(tokens))
        variables = []
        for i in range(n):
            variables.append(Variable(str(i),tuple(map(str,range(int(next(tokens)))))))
        count = int(next(tokens))
        if count < 0:
            raise ValueError('negative factor count')
        scopes = []
        for _ in range(count):
            arity = int(next(tokens))
            if arity < 0 or arity > n or (kind=='BAYES' and not arity):
                raise ValueError('invalid arity')
            scopes.append([next(tokens) for _ in range(arity)])
        factors = []
        for i,scope in enumerate(scopes):
            size = int(next(tokens))
            if size < 1:
                raise ValueError('empty UAI table')
            factors.append(Factor(str(i),scope,[weight(next(tokens)) for _ in range(size)],
                                  scope[-1] if kind=='BAYES' else None))
        if next(tokens,None) is not None:
            raise ValueError('trailing UAI tokens')
        obs = iter(evidence.split())
        k = int(next(obs))
        pairs = [(next(obs),int(next(obs))) for _ in range(k)]
        if k < 0 or next(obs,None) is not None:
            raise ValueError('wrong evidence count')
    except StopIteration as exc:
        raise ValueError('truncated UAI input') from exc
    if kind=='BAYES' and (count!=n or len({f.child for f in factors})!=n):
        raise ValueError('expected one table per child')
    return Model(source,variables,factors,pairs)
