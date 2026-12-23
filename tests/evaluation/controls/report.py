"""Generate measurements only. Interpretation is reviewed separately."""
import csv
import json


def load(path):
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError('empty '+str(path))
    return rows


def line(r):
    name = r['arm']
    if r['rep']=='R2':
        name += {'PLN':' unsupported','Jeffreys':' proxy','Plugin':' proxy',
                 'Roman':' class composition'}[name]
    unsupported = r['rep']=='R2' and r['arm']=='PLN'
    decisions = 'N/A | N/A' if unsupported else (
        f"{r['hit']} | {int(r['hit'])/int(r['n']):.2%}")
    return f"| {r['rep']} | {name} | {r['n']} | {r['invoked']} | {r['answered']} | {decisions} |"


def build(root):
    a = root/'analysis'
    rows = load(a/'cells.csv')
    cfg = json.loads((root/'matrix.json').read_text())
    if len(rows)!=len(cfg['cells']):
        raise ValueError('incomplete cells')
    ref = json.loads((a/'reference.json').read_text())
    lines = ['# ConceptNet measurements','',
             f"Reference records {sum(ref['counts'].values()):,}. "
             f"Write discrepancies {len(ref['differences'])}. "
             f"Maximum other delta {ref['maximum_nonwrite_delta']:.5g}.",
             '', 'Answer counts include unsupported diagnostic runs. The cutoff is '
             f"{cfg['threshold']}. Coverage uses every target."]
    for stage in ('prefix101295','cap128'):
        group = [r for r in rows if (r['stage'],r['policy'],r['setting'])==(stage,'fixed','S0')]
        if len(group)!=12:
            raise ValueError(stage)
        lines.extend(['','## '+stage,'','| Representation | Arm | Targets | Invoked | Answers | Accepted | Rate |',
                      '|---|---|---:|---:|---:|---:|---:|',*map(line,group)])
    for table in ('ranking','repeats','updates','paired','paths','thresholds','strata'):
        data = load(a/(table+'.csv'))
        lines.extend(['',f'[{table}](analysis/{table}.csv) contains {len(data):,} rows.'])
    (root/'report.md').write_text('\n'.join(lines)+'\n')
