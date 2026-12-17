from test_elimination import evaluate
from validation import compare

from test_proof import DAG


def run(execute):
    jobs = f'((Solve ((Factor ((X 2)) (1 3))) 4) (Prove {DAG} c))'
    start = f'(Queue v1 {jobs} () 0)'
    def runq(s,n,version='v1',cap=10000):
        return f'(Schedule.run {s} {version} {n} 10 {cap})'
    paused = runq(start,2)
    p,done,stale,mem,time = evaluate(execute,paused,
        f'(let (Paused $s) {paused} {runq("$s",4)})',
        runq(start,4,'v2'),runq(start,4,cap=1),runq(start,3).replace('3 10','3 0'))
    compare([p[0],p[1][3][0][0]], ['Paused','Evaluation'],'fair turn')
    compare([done[0],done[1],done[3]], ['Published','v1',0], 'drained')
    compare([stale,mem[0],time[0]],['Stale','MemoryLimit','Paused'],'guards')
