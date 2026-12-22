"""Durable shard markers, output and notifications for the ConceptNet controls."""
import json
import subprocess
import time

from .design import digest


def atomic(path, content):
    tmp = path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(content)
    tmp.replace(path)


def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)


def event(root, **fields):
    with (root/'events.jsonl').open('a') as f:
        print(encode(dict(at=time.time(),**fields)),file=f)


def notify(root, state, detail):
    body = f"{json.loads((root/'manifest.json').read_text())['run']} {detail}"
    try:
        r = subprocess.run(['notify-send','--app-name=ConceptNet benchmark',state,body],
                           capture_output=True,text=True,timeout=10)
        event(root,notify=state,rc=r.returncode,error=r.stderr)
        return r.returncode==0
    except (OSError,subprocess.TimeoutExpired) as exc:
        event(root,notify=state,error=str(exc))
        return False


def valid(path, fp, n):
    marker = path.with_suffix('.json')
    try:
        m = json.loads(marker.read_text())
        if (m['fingerprint']==fp and m['id']==path.stem and m['n']==n
                and m['sha']==digest(path.read_bytes())):
            return m
    except (OSError,ValueError,KeyError):
        pass
    return None
