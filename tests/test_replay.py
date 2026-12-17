from test_elimination import evaluate
from validation import compare

def run(execute):
    cp = '(Checkpoint 0 ((Case 1 ((initial (0.512 0.488)) (transition ((0.9 0.1) (0.2 0.8)))))))'
    first = '(Frame 7 3 ((1 1)) 0.1 0.9)'
    changed = '(Frame 7 4 ((0 0.5) (1 0.5)) 0.1 0.9)'
    a = f'(Replay.put (WindowState 0 () 0) {first})'
    b = f'(Replay.put {a} {changed})'
    old = f'(Replay.put (WindowState 0 () 0) {changed})'
    def solve(state):
        return f'(Replay.solve {state} {cp} 1 0)'
    smooth,full,late,widen,retry = evaluate(execute,solve(a),solve(old),solve(b),
        solve(b).replace('Checkpoint 0','Checkpoint 1'),f'(Replay.put {b} {changed})')
    compare(smooth[3][1],.7966819625838334,'full smoothing')
    compare(full[3],late[3],'replay')
    # One uncertain frame contributes the average of two likelihoods.
    compare(late[3][1], .488*(.9+.74)/(.1+.8*.488+.1+.8*.4416), 'clock mixture')
    compare(widen,'WiderReplay','checkpoint')
    compare([retry[1],retry[3]],[2,0],'duplicate and earliest change')
