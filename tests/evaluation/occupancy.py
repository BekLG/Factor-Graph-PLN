"""Read the pinned Occupancy archive without crossing protocol boundaries."""
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from math import isfinite
from zipfile import ZipFile
import csv
import json

from .catalog import ROOT, acquire, registry
from .splits import occupancy, write

SENSORS = ('Temperature','Humidity','Light','CO2','HumidityRatio')
FILES = ('datatraining.txt','datatest.txt','datatest2.txt')
MINUTE = timedelta(minutes=1)


@dataclass(frozen=True)
class Frame:
    time: datetime
    sensors: tuple
    label: int


def clean(rows, align):
    seen, conflicts = {},set()
    for r in rows:
        if seen.setdefault(r.time,r)!=r:
            conflicts.add(r.time)
    result = []
    for t in sorted(seen.keys()-conflicts):
        when = t+timedelta(seconds=1) if align and t.second==59 else t
        if result and when<=result[-1].time:
            raise ValueError('clock alignment collision')
        result.append(replace(seen[t],time=when))
    return result


def sequences(rows):
    groups = []
    for r in rows:
        if groups and r.time<=groups[-1][-1].time:
            raise ValueError('non-increasing timestamps')
        if not groups or r.time-groups[-1][-1].time>MINUTE:
            groups.append([])
        groups[-1].append(r)
    return groups


def read(raw):
    reader = csv.reader(raw.decode().splitlines())
    if tuple(next(reader))!=('date',*SENSORS,'Occupancy'):
        raise ValueError('unexpected sensor schema')
    for _,stamp,*values in reader:
        label = int(values.pop())
        sensors = tuple(map(float,values))
        if len(sensors)!=5 or not all(map(isfinite,sensors)) or label not in (0,1):
            raise ValueError('invalid reading')
        yield Frame(datetime.strptime(stamp,'%Y-%m-%d %H:%M:%S'),sensors,label)


def load(cache, align):
    source = next(s for s in registry() if s['format']=='occupancy')
    with ZipFile(acquire(source,cache,None)) as archive:
        raw = {f:list(read(archive.read(f))) for f in FILES}
    audit = occupancy((f,str(r.time),(r.sensors,r.label)) for f,rows in raw.items() for r in rows)
    pinned = json.loads((ROOT/'benchmarks/splits.json').read_text())['occupancy']['chronological']
    if audit!=pinned or audit['cross_file']:
        raise ValueError('split drift or cross-file leakage')
    official = {f:clean(rows,align) for f,rows in raw.items()}
    pooled = clean([r for rows in raw.values() for r in rows],align)
    chrono = {s:[] for s in ('development','validation','held-out')}
    for r in pooled:
        chrono[audit['days'][str(r.time.date())]].append(r)
    if not all(chrono.values()):
        raise ValueError('empty chronological partition')
    return dict(official=official,chronological=chrono)


def describe(rows):
    groups = sequences(rows)
    positives = sum(r.label for r in rows)
    return dict(first=str(rows[0].time),last=str(rows[-1].time),positive=positives,
                negative=len(rows)-positives,rows=len(rows),sequences=len(groups),
                jitter_breaks=sum((b.time-a.time).total_seconds()==61 for a,b in zip(rows,rows[1:])),
                gaps=[[str(a.time),str(b.time)] for a,b in zip(rows,rows[1:])
                      if (b.time-a.time).total_seconds()>61])


def prepare(cache,output):
    from .sensor_stream import manifest
    report, partitions = {},{}
    for clock,align in [('raw',False),('aligned',True)]:
        parts = load(cache,align)
        partitions[clock] = parts
        report[clock] = {name:{s:describe(rows) for s,rows in splits.items()}
                         for name,splits in parts.items()}
    write(output,'occupancy-splits.json',report)
    manifest(partitions,output)
