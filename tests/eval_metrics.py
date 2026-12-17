def run(execute):
    from evaluation.metrics import summarize, paired, run_group
    from evaluation.cases import designs, make
    from evaluation.workloads import select
    fork = make(next(d for d in designs() if d["name"]=="fork6"),11)
    assert [len(select(fork["edges"], ["X5"],mode)) for mode in ("forward","backward","hybrid")] == [5,3,2]
    rows = list(run_group(execute,next(designs()),[11,23],'single'))
    assert len(rows) == 2*3*7
    assert all(r['peak_kib']>0 and r['ms']>=0 for r in rows)
    a = [r for r in rows if r['method']=='pln_forward' and r['phase']=='cold']
    assert summarize(a)['matches']==2
    assert paired(a,a,'ms') == (0,0,0)
    stats = summarize([dict(ms=i+1, p=[None],status='Limit',peak_kib=5) for i in range(20)])
    assert stats['p95']==19 and stats['failures']==20 and stats['abstentions']==20
