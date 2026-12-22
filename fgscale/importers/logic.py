"""Finite positive, function-free ProbLog subset with shared Boolean choices."""
import re
from itertools import product
from .validation import weight
from .model import Factor, Model, Variable


def _atom(text):
    match = re.fullmatch(r'([a-z]\w*)(?:\(([\w,]+)\))?',text)
    if not match:
        raise ValueError(f'unsupported atom {text}')
    args = tuple(match[2].split(',')) if match[2] else ()
    if not all(re.fullmatch(r'[A-Za-z]\w*|\d+|_',v) for v in args):
        raise ValueError('unsupported argument')
    return match[1],args


def _ground(atom, env):
    pred,args = atom
    return pred+'('+','.join(env.get(a,a) for a in args)+')' if args else pred


def _parse(text):
    text = re.sub(r'%[^\n]*','',text)
    clauses = re.split(r'\.(?!\d)',text)
    if clauses.pop().strip():
        raise ValueError('unterminated clause')
    rules, queries, constants = [], [], set()
    for line,clause in enumerate(clauses,1):
        clause = re.sub(r'\s+','',clause)
        if clause.startswith('query(') and clause.endswith(')'):
            queries.append(_atom(clause[6:-1]))
            continue
        probability,sep,rule = clause.rpartition('::')
        p = weight(probability) if sep else 1.
        if not 0<=p<=1:
            raise ValueError('invalid probability')
        head,sep,tail = rule.partition(':-')
        atoms = [_atom(head)]
        if sep:
            atoms.extend(_atom(a) for a in re.split(r',(?![^()]*\))',tail))
        args = {v for _,params in atoms for v in params}
        if '_' in args:
            raise ValueError('wildcards only supported in queries')
        names = sorted(v for v in args if v[0].isupper())
        if any(v not in {a for _,params in atoms[1:] for a in params} for v in names):
            raise ValueError('unbound head variable')
        constants.update(args-set(names))
        rules.append((line,p,names,atoms))
    return rules,queries,sorted(constants)


def logic(text, source):
    """Unroll the monotone immediate consequence operator from all false."""
    rules,queries,domain = _parse(text)
    variables, factors, grounded = [], [], []
    gates = {}

    def emit(name,parents,values):
        variables.append(Variable(name,('false','true')))
        factors.append(Factor(name,parents+(name,),values,name))
        return name

    def combine(op,terms):
        # Fold constants and share identical subexpressions across rounds.
        identity = op=='and'
        result = identity
        for term in terms:
            if term is (not identity):
                return not identity
            if term is identity or term==result:
                continue
            if result is identity:
                result = term
                continue
            key = (op,result,term)
            if key not in gates:
                table = (1,0,1,0,1,0,0,1) if identity else (1,0,0,1,0,1,0,1)
                gates[key] = emit(f'@g{len(gates)}',(result,term),table)
            result = gates[key]
        return result

    for line,p,names,atoms in rules:
        for args in product(domain,repeat=len(names)):
            env = dict(zip(names,args))
            head,*body = [_ground(atom,env) for atom in atoms]
            choice = bool(p) if p in (0,1) else emit(
                f'@choice{line}({",".join(args)})',(),(1-p,p))
            grounded.append((head,body,choice))
    heads = sorted({h for h,_,_ in grounded})
    state = dict.fromkeys(heads,False)
    # For each world, at most one step per distinct head is necessary.
    for _ in heads:
        causes = {h:[] for h in heads}
        for head,body,choice in grounded:
            causes[head].append(combine('and',[choice]+[state.get(x,False) for x in body]))
        updated = {h:combine('or',causes[h]) for h in heads}
        if updated==state:
            break
        state = updated
    for h,v in state.items():
        if isinstance(v,bool):
            emit(h,(),(int(not v),int(v)))
        else:
            emit(h,(v,),(1,0,0,1))
    targets = []
    for pred,args in queries:
        start = len(targets)
        for h in heads:
            name,actual = _atom(h)
            if name==pred and len(args)==len(actual) and all(
                    a=='_' or a==b for a,b in zip(args,actual)):
                targets.append(h)
        if len(targets) == start:
            raise ValueError(f'no grounded query for {pred}')
    return Model(source,variables,factors,queries=targets)
