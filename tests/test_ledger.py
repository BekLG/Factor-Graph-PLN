from test_elimination import evaluate
from validation import compare

def run(execute):
    base = '(Ledger 0 () ())'
    hit = f'(Ledger.put {base} r (Row 1 0 1 2 Hit))'
    duplicate = f'(Ledger.put {hit} r (Row 1 0 1 2 Hit))'
    moved = f'(Ledger.put {hit} s (Row 1 0 1 2 Miss))'
    def read(state,rule):
        return f'(Ledger.read {state} {rule} (FG.new (Predict Lab A B 2) 0.5 0.5 0.02) 1)'
    a,b,c,d,e,f = evaluate(execute,hit,duplicate,moved,read(moved,'r'),read(moved,'s'),
        read(f'(Ledger.drop {moved} 1)','s'))
    compare(a,b,'retry')
    compare(sorted(c[3]),['r','s'],'invalidate old and new')
    compare(d[2:],f[2:],'clean rebuild')
    compare(e[2][1][0][1][1],['stv',0,.5],'corrected proof')
    compare(e[3:], [['Outcome',[0]],['Parameter',.25,.0625]], 'posterior')
