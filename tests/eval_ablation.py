from validation import compare


def run(execute):
    from evaluation.ablation import contrasts
    from evaluation.cases import designs
    rows = contrasts(next(designs()),11)
    compare(len(rows),3,'three interventions')
    for r in rows:
        assert r['left_ms']>0 and r['right_ms']>0 and r['delta_mae']<1e-7
    assert rows[-1]['right_reads'] < rows[-1]['left_reads']
