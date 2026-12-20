"""Paired BP.run timing of src/bp.metta at an old revision against the current code.

Each PeTTa process loads both versions: the old file with every BP. renamed to Old.
"""
from pathlib import Path
from random import Random
from statistics import median
import csv
import hashlib
import json
import os
import re
import subprocess
import sys

from benchmark import CASES, problem
from .metrics import write

ROOT = Path(__file__).resolve().parents[2]
# The last main commit before BP.inputs used one sorted inbox per sweep.
REV = 'd464aa8fa53956620b3d715bd607ae475a6bf25d'
ARGS = '150 0.000000001 0.8'
RUN = {'Old': 'Old.run', 'New': 'BP.run'}
NOISE = (('two_loops_11', 10), ('ring48', 6), ('chain96', 6))
BAND = (0.95, 1.05)
SAMPLE = re.compile(r'^\(Sample (\d+) ([AB]) (Old|New) (\S+) (\(Result .*\))\)$', re.M)
BELIEF = re.compile(r'\(Belief (\S+) \(([^()]*)\)\)')


def old_source(rev):
    text = subprocess.run(['git', '-C', str(ROOT), 'show', rev + ':src/bp.metta'],
                          check=True, capture_output=True, text=True).stdout
    # Each old definition must get an Old. name that no current module uses.
    heads = re.findall(r'^\(= \((\S+)', text, re.M)
    current = ''.join(f.read_text() for f in sorted((ROOT/'src').glob('*.metta')))
    if not heads or any(not h.startswith('BP.') for h in heads) or 'Old.' in current + text:
        raise RuntimeError(f'{rev}:src/bp.metta cannot load next to the current code')
    return text


def larger():
    # Binary implication graphs with the number draws of tests/benchmark.py.
    def chain(n):
        return [(i, i+1) for i in range(1, n)]
    def grid(k):
        at = lambda r, c: r*k + c + 1
        return [arc for r in range(k) for c in range(k) for arc in
                ([(at(r, c), at(r, c+1))] if c+1 < k else []) + ([(at(r, c), at(r+1, c))] if r+1 < k else [])]
    def loopy(n, rng):
        # A random recursive spanning tree, then distinct extra arcs up to 1.5 arcs per node.
        arcs = [(rng.randint(1, i-1), i) for i in range(2, n+1)]
        seen = {frozenset(arc) for arc in arcs}
        while len(arcs) < round(1.5*n):
            arc = tuple(sorted(rng.sample(range(1, n+1), 2)))
            if frozenset(arc) not in seen:
                seen.add(frozenset(arc))
                arcs.append(arc)
        return arcs
    spec = ([('chain', f'chain{n}', n, chain(n)) for n in (24, 48, 96, 192)]
            + [('ring', f'ring{n}', n, chain(n) + [(n, 1)]) for n in (24, 48, 96)]
            + [('grid', f'grid{k}x{k}', k*k, grid(k)) for k in (3, 4, 5, 6)]
            + [('tree', f'tree{n}', n, [(i, c) for i in range(1, n+1) for c in (2*i, 2*i+1) if c <= n])
               for n in (15, 31, 63)]
            + [('star', f'star{k}', k+1, [(1, j) for j in range(2, k+2)]) for k in (8, 16, 32)]
            + [('star', 'star32in', 33, [(j, 1) for j in range(2, 34)])]
            + [('loopy', f'loopy{n}s{s}', n, None) for n in (12, 24, 48) for s in (1, 2)])
    for family, name, n, arcs in spec:
        rng = Random('speed-' + name)
        arcs = arcs or loopy(n, rng)
        p = rng.randint(30, 70) / 100
        fs = [f'(Factor ((A1 2)) ({1-p} {p}))']
        for a, b in arcs:
            t = rng.randint(35, 85) / 100
            fs.append(f'(Factor ((A{a} 2) (A{b} 2)) ((0.98 0.02) ({1-t} {t})))')
        yield dict(part='B', family=family, graph=name, nodes=n, edges=2*len(arcs)+1, fs='(' + ' '.join(fs) + ')')


def graphs():
    for case, (arcs, target) in CASES.items():
        for seed in (11, 23, 47):
            fs = re.fullmatch(r'\(BP\.run (\(.*\)) ' + re.escape(ARGS) + r'\)', problem(arcs, target, seed)[2])[1]
            yield dict(part='A', family=case, graph=f'{case}_{seed}', nodes=len(set(arcs.replace(' ', ''))),
                       edges=2*len(arcs.split())+1, fs=fs)
    yield from larger()


def plan(cases):
    # (graph, arm A, arm B, first pair, pairs). chain192 uses two processes to stay well
    # below the 180 s limit of each PeTTa process.
    for g in cases:
        pairs, parts = (10, 1) if g['part'] == 'A' else (6, 2 if g['nodes'] >= 192 else 1)
        for i in range(parts):
            yield g, 'Old', 'New', 1 + i*pairs//parts, pairs//parts
    by = {g['graph']: g for g in cases}
    for name, pairs in NOISE:
        for arm in RUN:
            yield by[name], arm, arm, 1, pairs


def program(fs, a, b, first, pairs):
    # One warmup per arm, then timed pairs in alternating order: odd pairs A B, even pairs B A.
    order = [(0, 'A', a), (0, 'B', b)]
    for i in range(first, first + pairs):
        order += [(i, 'A', a), (i, 'B', b)] if i % 2 else [(i, 'B', b), (i, 'A', a)]
    return ''.join(f'!(println! (let* (($start (current-time)) ($v ({RUN[arm]} {fs} {ARGS})) '
                   f'($end (current-time))) (Sample {i} {slot} {arm} (- $end $start) $v)))\n'
                   for i, slot, arm in order)


def difference(ref, text):
    # Max abs belief difference, or None if the status, sweeps or variables differ.
    def parse(s):
        beliefs = BELIEF.findall(s)
        return s.split()[1:3], [n for n, _ in beliefs], [[float(x) for x in v.split()] for _, v in beliefs]
    (k, names, a), (j, other, b) = parse(ref), parse(text)
    if k != j or names != other or [len(x) for x in a] != [len(y) for y in b]:
        return None
    return max((abs(u - v) for x, y in zip(a, b) for u, v in zip(x, y)), default=0.0)


def summarize(g, rows):
    pairs = {}
    for r in rows:
        if r['pair']:
            pairs.setdefault(r['pair'], {})[r['slot']] = r['ms']
    a, b = [p['A'] for p in pairs.values()], [p['B'] for p in pairs.values()]
    diffs = [r['max_diff'] for r in rows]
    same = None not in diffs and max(diffs) <= 1e-12
    return dict(part=g['part'], family=g['family'], graph=g['graph'], nodes=g['nodes'], edges=g['edges'],
                comparison=rows[0]['comparison'], pairs=len(pairs), a_ms=median(a), b_ms=median(b),
                paired=median(p['A'] / p['B'] for p in pairs.values()), of_medians=median(a) / median(b),
                status=rows[0]['status'], sweeps=rows[0]['sweeps'], identical=same,
                same_text=all(r['same_text'] for r in rows), max_diff=max(diffs) if same else None)


def compare(execute, folder, rev=None):
    rev = rev or REV
    folder.mkdir(parents=True, exist_ok=True)
    text = old_source(rev)
    old = text.replace('BP.', 'Old.')
    load = os.getloadavg()
    cases = list(graphs())
    groups = {}
    for g, a, b, first, pairs in plan(cases):
        out = execute(f'inbox_{g["graph"]}_{a}_{b}_{first}', old + '\n' + program(g['fs'], a, b, first, pairs), True)
        found = SAMPLE.findall(out)
        if len(found) != 2 + 2*pairs:
            raise RuntimeError(f'{g["graph"]}: missing samples\n{out[-500:]}')
        comparison = f'{a}_{b}'.lower()
        rows = groups.setdefault((g['graph'], comparison), [])
        ref = rows[0]['result'] if rows else found[0][4]
        for i, slot, arm, seconds, result in found:
            rows.append(dict(graph=g['graph'], comparison=comparison, pair=int(i), slot=slot, arm=arm,
                             ms=1000*float(seconds), status=result.split()[1], sweeps=int(result.split()[2]),
                             max_diff=difference(ref, result), same_text=result == ref, result=result))
        print(g['graph'], comparison, len(found), 'samples', flush=True)
    by = {g['graph']: g for g in cases}
    records = [summarize(by[name], rows) for (name, _), rows in groups.items()]
    samples = [{k: v for k, v in r.items() if k != 'result'} for rows in groups.values() for r in rows]
    write(folder/'samples.jsonl.gz', samples)
    with (folder/'summary.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=records[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)
    sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
    manifest = dict(rev=rev, old_bp_sha256=sha(text), new_bp_sha256=sha((ROOT/'src/bp.metta').read_text()),
                    args=ARGS, noise=dict(NOISE), band=BAND, load_start=load, load_end=os.getloadavg(),
                    python=sys.version, platform=sys.platform)
    (folder/'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    report(records, len(samples))


def report(records, count):
    print('graph comparison pairs A-ms B-ms paired ratio-of-medians status sweeps identical max-diff')
    for r in records:
        print(r['graph'], r['comparison'], r['pairs'], f"{r['a_ms']:.3f} {r['b_ms']:.3f} {r['paired']:.3f} "
              f"{r['of_medians']:.3f}", r['status'], r['sweeps'], r['identical'], r['max_diff'])
    main = [r for r in records if r['comparison'] == 'old_new']
    print(f"median paired ratio over the 12 benchmark cases: {median(r['paired'] for r in main if r['part'] == 'A'):.3f}")
    for family in dict.fromkeys(r['family'] for r in main if r['part'] == 'B'):
        values = [r['paired'] for r in main if r['part'] == 'B' and r['family'] == family]
        print(f'{family}: median paired ratio {median(values):.2f}, min {min(values):.2f}')
    noise = [r for r in records if r['comparison'] != 'old_new']
    inside = sum(BAND[0] <= r['paired'] <= BAND[1] for r in noise)
    print(f'noise: {inside} of {len(noise)} same-arm paired ratios inside {BAND[0]}-{BAND[1]}')
    different = [r['graph'] for r in records if not r['identical']]
    if different:
        raise AssertionError(f'different results: {different}')
    print(f'PASS same status, sweeps and beliefs within 1e-12 in all {count} samples')
