"""Rebuild the Section 11.2 artifacts twice without reusing generated inputs."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import gzip
import json
import math
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = (
    'splits.json','profiles.json','import-check.json','bif.json','bif.jsonl','uai.json',
    'references.json','reference-answers.json.gz','reference-coverage.json',
    'logic.json','rings.jsonl','worlds.json','logic-pairs.json','logic-replay.json',
    'uncertainty-trials.jsonl','uncertainty-reference.json','uncertainty-predictions.json',
    'uncertainty-scores.json','occupancy-splits.json','occupancy-origins.json',
    'occupancy-models.json','occupancy-scores.json','occupancy-reliability.png',
)


def proof_match(left,right):
    def semantic(record):
        return {k:v for k,v in record.items() if k!='petta_sha256'}
    return semantic(left)==semantic(right)


def without_times(data):
    for row in data['paired']:
        for arm in ('graph','vanilla'):
            for key in ('translation_ms','preparation_ms','query_ms'):
                if key in row.get(arm,{}):
                    value = row[arm][key]
                    if not math.isfinite(value) or value<0:
                        raise ValueError('invalid timing')
                    row[arm][key] = 0.
    return data


def compare(left,right,name):
    a,b = left/name,right/name
    if not a.is_file() or not b.is_file():
        return 'missing'
    if a.read_bytes()==b.read_bytes():
        return 'identical'
    if name=='logic-pairs.json':
        if without_times(json.loads(a.read_text()))==without_times(json.loads(b.read_text())):
            return 'timing-only'
    if name.endswith('.gz') and gzip.decompress(a.read_bytes())==gzip.decompress(b.read_bytes()):
        return 'compression-only'
    return 'changed'


def rebuild(work,cache):
    output = work/'benchmarks'
    output.mkdir(parents=True)
    shutil.copy2(ROOT/'benchmarks/sources.json',output)
    for name in ('run.py','datasets.py'):
        shutil.copy2(ROOT/name,work)
    for name in ('tests','vendor','src','examples','fgscale','.venv/libdai-build'):
        shutil.copytree(ROOT/name,work/name,ignore=shutil.ignore_patterns('__pycache__','*.o'))
    env = dict(os.environ, PYTHONHASHSEED='1977', MPLCONFIGDIR=str(work/'mpl'),
               XDG_CACHE_HOME=str(work/'cache'), PYTHONDONTWRITEBYTECODE='1')
    def call(*args):
        print(work.name,*args,flush=True)
        subprocess.run([sys.executable,*args],cwd=work,env=env,check=True)
    for action in ('profile','references','compare','bif','uai','logic','uncertainty',
                   'occupancy','occupancy-pilot'):
        call('datasets.py',action,'--cache',str(cache))
    for mode in ('logic','logic-replay','uncertainty'):
        call('run.py',mode)
    call('run.py','logic-replay','october','--petta','vendor/PeTTa-October')
    default = json.loads((output/'logic-replay.json').read_text())
    october = json.loads((work/'october/logic-replay.json').read_text())
    if default['petta_sha256']==october['petta_sha256'] or not proof_match(default,october):
        raise ValueError('runtime identity or proof replay mismatch')
    return output


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--cache',type=Path,default=ROOT/'.datasets')
    parser.add_argument('--output',type=Path,default=ROOT/'benchmarks/validation.json')
    parser.add_argument('--work',type=Path,help='retain both builds under a new directory')
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        if args.work:
            work = args.work.resolve()
            work.mkdir(parents=True,exist_ok=False)
        first,second = [rebuild(work/key,args.cache.resolve()) for key in ('first','second')]
        report = {}
        for name in OUTPUTS:
            pairs = [compare(ROOT/'benchmarks',first,name),compare(ROOT/'benchmarks',second,name),
                     compare(first,second,name)]
            report[name] = dict(first=pairs[0],second=pairs[1],between=pairs[2])
            if pairs[2]=='identical':
                report[name]['sha256'] = sha256((first/name).read_bytes()).hexdigest()
        drift = [name for name,row in report.items() if {'changed','missing'} & set(row.values())]
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(dict(artifacts=report,drift=drift,
            runtime_replays_matched=2),indent=2,sort_keys=True)+'\n')
        if drift:
            raise SystemExit(f'fixture drift: {drift}')
        print(f'PASS {len(report)} artifacts in two clean builds')


if __name__=='__main__':
    main()
