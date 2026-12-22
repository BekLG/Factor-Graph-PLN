"""Single-worker development probes. The deployment cgroup is a separate check."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def rss_bytes(pid):
    if sys.platform=='darwin':
        from ctypes import CDLL, c_uint64, get_errno, sizeof
        # PROC_PIDTASKINFO starts with virtual and resident sizes in bytes.
        task = (c_uint64*12)()
        proc = CDLL('/usr/lib/libproc.dylib',use_errno=True)
        if proc.proc_pidinfo(pid,4,0,task,sizeof(task)) != sizeof(task):
            raise OSError(get_errno(),'cannot sample worker resident size')
        return task[1]
    pages = Path(f'/proc/{pid}/statm').read_text().split()
    return int(pages[1])*os.sysconf('SC_PAGE_SIZE')


def monitor(argv,seconds,memory):
    start = time.monotonic()
    status,peak = None,0
    with subprocess.Popen(argv,start_new_session=True,stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL) as process:
        try:
            while process.poll() is None:
                try:
                    peak = max(peak,rss_bytes(process.pid))
                except (ProcessLookupError,FileNotFoundError):
                    # A short-lived process can disappear from the task list
                    # just before waitpid reports its exit.
                    process.wait(timeout=.5)
                    break
                if peak>memory:
                    status = 'memory'
                    break
                if time.monotonic()-start>=seconds:
                    status = 'timeout'
                    break
                time.sleep(.005)
        finally:
            if process.poll() is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
            code = process.wait()
    wall = time.monotonic()-start
    if status is None:
        # Exit 70 is the probe's explicit, retryable infrastructure signal.
        status = 'timeout' if wall>seconds else {0:'ok',70:'infrastructure'}.get(code,'failed')
    return dict(status=status,peak_bytes=peak,wall_s=wall,returncode=code)


def attempt(path,job,argv,seconds,memory):
    """Resume only a matching infrastructure failure. One writer per journal."""
    log = json.loads(path.read_text()) if path.exists() else []
    digest = sha256(json.dumps([argv,seconds,memory]).encode()).hexdigest()
    previous = [r for r in log if r['job']==job]
    if previous:
        last = previous[-1]
        if last['digest']!=digest:
            raise ValueError('job definition changed')
        if last['status']!='infrastructure':
            return last
    row = dict(job=job,digest=digest,attempt=len(previous)+1,**monitor(argv,seconds,memory))
    tmp = path.with_suffix('.partial')
    tmp.write_text(json.dumps(log+[row]))
    tmp.replace(path)
    return row
