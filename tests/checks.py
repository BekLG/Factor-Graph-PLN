"""Differential PeTTa tests plus independent exact-rational probability oracles."""
from fractions import Fraction as F
from itertools import product
from math import isclose
from random import Random
import re

def verify(ok, msg):
    if not ok:
        raise AssertionError(msg)

def probe(execute, name, expressions, extended, setup=''):
    # collapse makes missing/multiple results observable, including /safe failures.
    source = setup+'\n'+'\n'.join(f'!(println! (Probe {key} (collapse {expr})))'
                                for key,expr in expressions.items())
    output = execute(name,source,extended)
    rows = re.findall(r'^\(Probe (\S+) (.*)\)$',output,re.M)
    data = dict(rows)
    verify(len(rows)==len(expressions) and data.keys()==expressions.keys(),
           f'{name}: missing or duplicate probes {expressions.keys()-data.keys()}\n{output[-500:]}')
    return data

def run(execute):
    native,wrapped={},{}
    def pair(key,left,right):
        native[key]=left
        wrapped[key]=right
    rng=Random(1977)
    def tv(s,c):
        return f'(stv {s} {c})'
    def fact(v,i):
        return f'(Sentence ((At Lab 4 A) {v}) ({i}))'
    def link(x,y,d,v,i):
        return f'(Sentence ((Predict Lab {x} {y} {d}) {v}) ({i}))'
    def deduction(key,a,b,c,u,v):
        pair(key,f'(Truth_Deduction {a} {b} {c} {u} {v})',
             f'(FG.tv (FG.td {link("A","B",2,u,8)} {link("B","C",3,v,9)} {a} {b} {c}))')
    for i in range(32):
        s,c,u,v=[rng.randrange(101)/100 for _ in range(4)]
        a,b=tv(s,c),tv(u,v)
        pair(f'mp{i}',f'(Truth_ModusPonens {a} {b})',
             f'(FG.tv (FG.mp {fact(a,3)} {link("A","B",2,b,2)}))')
        pair(f'neg{i}',f'(Truth_Negation {a})',f'(FG.tv (FG.neg {fact(a,1)}))')
        pair(f'rev{i}',f'(Truth_Revision {a} {b})',
             f'(FG.tv (FG.revise {fact(a,3)} {fact(b,2)}))')
        # Half of the trials use marginals .5 so both links are always feasible.
        marg=[tv(.5 if i%2 else rng.random(),.77) for _ in range(3)]
        deduction(f'td{i}',*marg,a,b)
    for key,b in [('threshold',.9999),('near',.99995),('unity',1)]:
        deduction(key,tv(.5,1),tv(b,1),tv(b*.5,1),tv(1,.8),tv(.5,.9))
    deduction('invalid',tv(.8,1),tv(.2,1),tv(.4,1),tv(.9,.8),tv(.5,.9))
    for key,c1,c2 in [('emptyRev',0,0),('infinite',1,.2)]:
        a,b=tv(.8,c1),tv(.2,c2)
        pair(key,f'(Truth_Revision {a} {b})',
             f'(FG.tv (FG.revise {fact(a,1)} {fact(b,2)}))')
    a,b,c=tv(.6,.5),tv(.8,.75),tv(.4,.9)
    cmd=fact(a,3)
    first=link('A','B',2,b,2)
    second=link('B','C',3,c,1)
    pair('chain',f'(Truth_ModusPonens (Truth_ModusPonens {a} {b}) {c})',
         f'(FG.tv (FG.path {cmd} ({first} {second})))')
    pair('query',f'(PLN.Query ({cmd} (Sentence ((Implication (At Lab 4 A) (At Lab 6 B)) {b}) (2))) (At Lab 6 B) 4)',
         f'(FG.query ({cmd}) ((Anchor 4 {first})) (At Lab 6 B) 4)')
    left=probe(execute,'vanilla',native,False)
    right=probe(execute,'temporal',wrapped,True)
    for k,v in left.items():
        verify(v==right[k],f'{k}: vanilla {v} vs temporal {right[k]}')
        if k in ('emptyRev','infinite') or (k.startswith('rev') and ' 1.0)' in native[k]):
            verify(v=='()',f'{k}: expected empty, got {v}')
        else:
            verify(v.count('(stv ')==1,f'{k}: no unique STV {v}')
    verify(left['query']=='(((stv 0.488 0.18) (2 3)))',left['query'])
    verify(left['invalid']=='((stv 1 0))',left['invalid'])
    print(f'PASS {len(native)} exact differential comparisons (separate vanilla and temporal PeTTa processes)')
    print('  native query:',left['query'],' near unity:',left['near'],' invalid:',left['invalid'])

    setup="""
(= (T.new) (FG.new (Predict Lab Turn Visible 2) 0.5 0.5 0.02))
(= (T.trace) (FG.trace (T.new)
 ((Row 1 0 1 2 Hit) (Row 2 1 0 3 Hit) (Row 3 2 1.0 4 Miss)
  (Row 4 3 1 5 Hit) (Row 5 4 1 6 Pending))))
(= (T.cam) (FG.ingest (FG.new (Predict Lab A B 2) 8.5 2.5 0.02)
                       (Row 9 1 1 3 (Sensor 0.1 0.9))))
(= (T.noisy) (FG.trace (T.new)
 ((Row 11 0 1 2 (Sensor 0.1 0.9)) (Row 12 2 0.3 4 (Sensor 0.7 0.2))
  (Row 13 4 1 6 Hit) (Row 14 6 1 8 Miss) (Row 15 8 1 10 (Sensor 0.2 0.5)))))
"""
    expr,expect={},{}
    def check(k,x,val):
        expr[k]=x
        expect[k]=val
    direct='((Sentence ((Predict Lab Turn Visible 2) (stv 0.6666666666666666 0.75)) (1 3 4)))'
    check('counts','(FG.direct (T.trace) 1)',direct)
    check('duplicate','(FG.direct (FG.ingest (T.trace) (Row 1 0 1 2 Hit)) 1)',direct)
    check('softCounts','(FG.direct (FG.ingest (T.trace) (Row 7 5 1 7 (Sensor 0.1 0.9))) 1)',direct)
    check('stamp',f'(FG.mp {cmd} {link("A","B",2,b,3)})','()')
    check('context',f'(FG.mp {cmd} {first.replace("Lab","Other")})','()')
    check('badMiddle',f'(FG.td {first} {first} {a} {b} {c})','()')
    check('overlapTD',f'(FG.td {first} {link("B","C",3,c,2)} {a} {b} {c})','()')
    check('overlapRev',f'(FG.revise {cmd} {cmd})','()')
    check('roundtrip',f'(FG.lift (FG.ground 7 {first}))',f'({first})')
    check('shift',f'(FG.shift 2 {cmd})',f'({cmd.replace("Lab 4","Lab 6")})')
    check('path',f'(FG.path {cmd} ({first} {second}))',
          f'((Sentence ((At Lab 9 C) {left["chain"][1:-1]}) (1 2 3)))')
    check('duration',f'(FG.td {first} {second} (stv 0.5 1) (stv 0.5 1) (stv 0.5 1))',
          '((Sentence ((Predict Lab A C 5) (stv 0.44000000000000006 0.21600000000000005)) (1 2)))')
    check('badTime','(FG.ingest (T.new) (Row 3 1 1 4 Hit))','()')
    check('badP','(FG.ingest (T.new) (Row 3 1 1.1 3 Hit))','()')
    check('badPrior','(FG.new (Predict Lab A B 1) 0 1 0.5)','()')
    check('noData','(FG.direct (T.new) 1)','()')
    check('conflict','(FG.posterior (FG.ingest (T.new) (Row 1 0 1 2 (Sensor 0 0))))','()')
    check('drop','(FG.mean (FG.posterior (FG.remove (T.cam) 9)))',F(17,22))
    check('correct','(FG.mean (FG.posterior (FG.ingest (T.cam) (Row 9 1 1 3 Miss))))',F(17,24))
    check('cavity','(FG.out (T.cam) 9 1)',F(17,22))
    check('event','(FG.event (T.cam) 9)',F(153,158))
    check('future','(FG.mean (FG.posterior (T.cam)))',F(187,237))
    check('neutral','(FG.variance (FG.posterior (FG.ingest (T.new) (Row 3 1 1 3 (Sensor 0.7 0.7)))))',F(1,8))
    check('hard','(FG.mean (FG.posterior (T.trace)))',F(5,8))
    check('pending','(FG.event (T.trace) 5)',F(5,8))
    check('missing','(FG.event (T.trace) 42)','()')
    # Integrate all five outcome assignments using exact rational arithmetic.
    factors=[(100,1,9),(30,7,2),(100,0,10),(100,10,0),(100,2,5)]
    z=m=m2=hit=0
    for bits in product([0,1],repeat=len(factors)):
        # Enumerate the uncertain second trigger separately from the outcomes.
        for active in (0,1):
            aa=bb=F(1,2)
            w=F(3 if active else 7,10)
            for i,(bit,(_,lo,hi)) in enumerate(zip(bits,factors)):
                w*=F(hi if bit else lo,10)
                if i==1 and not active:
                    w*=F(1 if bit else 49,50)
                else:
                    w*=(aa if bit else bb)/(aa+bb)
                    aa+=bit
                    bb+=1-bit
            z+=w
            m+=w*aa/(aa+bb)
            m2+=w*aa*(aa+1)/((aa+bb)*(aa+bb+1))
            hit+=bits[1]*w
    check('mixedMean','(FG.mean (FG.posterior (T.noisy)))',m/z)
    check('mixedVar','(FG.variance (FG.posterior (T.noisy)))',m2/z-(m/z)**2)
    check('mixedEvent','(FG.event (T.noisy) 12)',hit/z)
    check('evidence','(let (Mix $a $b $ws $z) (FG.posterior (T.noisy)) $z)',z)
    steps='((Step 0.8 0.1 0.1 0.9) (Step 0.6 0.2 0.8 0.3))'
    z=past=now=0
    for x,y,t in product([0,1],repeat=3):
        def bern(b,p): return p if b else 1-p
        w=bern(x,F(488,1000))*bern(y,F(8 if x else 1,10))*F(9 if y else 1,10)
        w*=bern(t,F(6 if y else 2,10))*F(3 if t else 8,10)
        z+=w
        past+=w*x
        now+=w*t
    check('filter',f'(FG.filter 0.488 {steps})',now/z)
    check('smooth',f'(FG.smooth 0.488 {steps})',past/z)
    check('trigger','(FG.trigger (FG.ingest (T.new) (Row 1 0 0.5 2 (Sensor 0.1 0.9))) 1)', F(125,154))
    check('retract','(FG.direct (FG.remove (T.trace) 3) 1)',
          '((Sentence ((Predict Lab Turn Visible 2) (stv 1 0.6666666666666666)) (1 4)))')
    check('fromTrace','(FG.query ((Sentence ((At Lab 7 Turn) (stv 0.6 0.5)) (10))) ((Anchor 7 (FG.direct (T.trace) 1))) (At Lab 9 Visible) 4)',
          '(((stv 0.408 0.15) (1 3 4 10)))')
    for label,graph in [('before','(T.trace)'), ('after','(FG.ingest (T.trace) (Row 6 9 1 11 (Sensor 0.1 0.9)))')]:
        check(label,f'(let (Answer $proof $param) (FG.answer {graph} 1 (Sentence ((At Lab 7 Turn) (stv 0.6 0.5)) (10))) $proof)',
              '((Sentence ((At Lab 9 Visible) (stv 0.408 0.15)) (1 3 4 10)))')
    actual=probe(execute,'graph',expr,True,setup)
    for k,v in expect.items():
        observed=actual[k]
        if isinstance(v,str):
            ok=observed==v
        else:
            ok=isclose(float(observed[1:-1]),float(v),rel_tol=1e-12,abs_tol=1e-12)
        verify(ok,f'{k}: {observed} expected {v}')
    print(f'PASS {len(expr)} graph, timing, provenance and numerical checks')
    print('  event:',actual['event'],' next trial:',actual['future'],' mixed variance:',actual['mixedVar'])

    # Two parallel factors form a cycle. Each fixed-point message is the
    # Perron eigenvector of [[3,1],[1,1]]. The belief squares its entries.
    edge = '(Factor ((A 2) (B 2)) ((3 1) (1 1)))'
    loop = f'({edge} {edge})'
    tree = ('((Factor ((A 2) (B 3) (C 2)) (((1 0) (0 2) (1 1)) ((0 3) (0 0) (4 0)))) '
            '(Factor ((A 2)) (0 1)) (Factor ((D 2)) (3 1)))')
    cases = {
        'cycle': f'(BP.run {loop} 100 0.0000000001 0.7)',
        'limit': f'(BP.run {loop} 1 0.01 0.1)',
        'tree': f'(BP.run {tree} 8 0.000000001 1)',
        'conflict': '(BP.run ((Factor ((A 2)) (1 0)) (Factor ((A 2)) (0 1))) 5 0 1)',
        'badShape': '(BP.run ((Factor ((A 2)) (1 2 3))) 5 0 1)',
        'duplicate': '(BP.run ((Factor ((A 2) (A 2)) ((1 2) (3 4)))) 5 0 1)',
        'negative': '(BP.run ((Factor ((A 2)) (-1 2))) 5 0 1)',
        'domain': '(BP.run ((Factor ((A 2)) (1 1)) (Factor ((A 3)) (1 1 1))) 5 0 1)',
    }
    bp = probe(execute, 'bp', cases, True)
    for k in ('conflict', 'badShape', 'duplicate', 'negative', 'domain'):
        verify(bp[k] == '()', bp[k])
    verify(bp['limit'].startswith('((Result Limit 1 '), bp['limit'])
    verify(isclose(float(bp['limit'].split()[3]), 1/3), bp['limit'])
    p = (2 - 2**0.5)/4
    for k, expected in [('cycle', dict(A=[1-p,p], B=[1-p,p])),
                        ('tree', dict(A=[0,1], B=[3/7,0,4/7], C=[4/7,3/7], D=[.75,.25]))]:
        verify(bp[k].startswith('((Result Converged '), bp[k])
        beliefs = dict(re.findall(r'\(Belief (\w+) \(([^)]+)\)\)', bp[k]))
        verify(beliefs.keys() == expected.keys(), bp[k])
        for x, vector in expected.items():
            got = list(map(float, beliefs[x].split()))
            verify(len(got) == len(vector) and all(abs(a-b)<1e-9 for a,b in zip(got, vector)), bp[k])
    print(f'PASS {len(cases)} BP checks including analytic cycle and finite-domain tree')

    import validation
    validation.run(execute)
    import audit
    audit.feedback(execute)
    audit.mapping(execute)
    audit.stress(execute)
    validation.proofs(execute)
    import example_checks
    example_checks.fetch(execute)
    example_checks.loop(execute)
