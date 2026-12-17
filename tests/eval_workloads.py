from validation import compare


def run(execute):
    from evaluation.workloads import native, select, targets
    edges = [('A','B',.8),('B','C',.7),('A','D',.45),('E','C',.3)]
    compare([len(select(edges,['C'],mode)) for mode in ('forward','backward','hybrid')],
            [4,3,2], 'retrieval')
    compare(targets(['A','B','C'],'single'), ['C'], 'single')
    compare(targets(['A','B','C'],'all'), ['A','B','C'], 'all')
    jobs = [(.6,edges[:3],['B','C'],mode) for mode in ('forward','backward','hybrid')]
    for row in native(execute,jobs):
        compare(row['p'],[.488,.35184],'answers')
        compare(row['matches'],2,'native STV and stamps')
    compare(native(execute,jobs[:1],ms=0)[0]['status'],'Timeout','deadline')
