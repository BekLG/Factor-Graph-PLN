"""Account for all competition inputs. Final archives are parse-only."""
from collections import Counter
from contextlib import ExitStack
from importlib.metadata import version
import json
from zipfile import ZipFile

from .catalog import ROOT, acquire, registry
from .splits import write
from .uai_io import Request


def tuning_check(request, archive, row):
    from .uai_tuning import validate
    return validate(request, archive, row)


def inspect(row, archive):
    task = row['task']
    prefix = {'development':'Tuning', 'held-out':'Final'}[row['split']]
    if (row['file'] != f'{prefix}-{task}.zip' or
            not row['member'].startswith(task+'/') or
            row['id'] != row['file']+'/'+row['member']):
        raise ValueError('archive, task and split disagree')
    if row['status'] != 'include':
        return dict(status=row['status'], reason=f"quarantined against {row['source']}")
    try:
        request = Request.load(row, archive)
    except (KeyError, ValueError) as exc:
        return dict(status='unsupported', reason=str(exc))
    if prefix == 'Final':
        return dict(status='reserved', reason='2022 final, parse only until frozen evaluation')
    return tuning_check(request, archive, row)


def prepare(cache, output, split):
    manifest = json.loads((ROOT/'benchmarks/splits.json').read_text())['models']
    sources = {r['file']:r for r in registry()}
    rows = []
    archives = {}
    with ExitStack() as stack:
        for row in manifest:
            if row['task'] not in ('MAR','PR') or (split and row['split'] != split):
                continue
            name = row['file']
            if name not in archives:
                path = acquire(sources[name], cache, None)
                archives[name] = stack.enter_context(ZipFile(path))
            result = inspect(row, archives[name])
            rows.append(dict(id=row['id'], split=row['split'], task=row['task'], **result))
    report = dict(counts=dict(Counter(r['status'] for r in rows)), rows=rows)
    if split != 'held-out':
        from .uai_tuning import LIMIT
        report.update(table_entry_limit=LIMIT, versions={p:version(p) for p in ('numpy','pygms')})
    write(output, 'uai.json' if not split else f'uai-{split}.json', report)
    print(report['counts'])
