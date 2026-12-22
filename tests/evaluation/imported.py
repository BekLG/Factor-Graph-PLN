"""Load verified inventory entries one model at a time."""
import gzip
import json
from zipfile import ZipFile

from fgscale.importers import bif, logic, uai
from .catalog import acquire, fixture, registry, ROOT


def models(cache, split=None, task=None):
    files = {r['file']:r for r in registry()}
    checked = {}
    entries = json.loads((ROOT/'benchmarks/splits.json').read_text())['models']
    for row in entries:
        if task and row["task"] != task:
            continue
        if row['status']!='include' or (split and row['split']!=split):
            continue
        name = row['file']
        if name not in checked:
            checked[name] = acquire(files[name],cache,None)
        path = checked[name]
        if row['task']=='BIF':
            with gzip.open(path,'rt') as stream:
                yield row,bif(stream.read(),row['id'])
        elif row['task']=='ProbLog':
            yield row,logic(fixture(path.read_text()).decode(),row['id'])
        else:
            with ZipFile(path) as z:
                member = row['member']
                yield row,uai(z.read(member).decode(),row['id'],z.read(member+'.evid').decode())
