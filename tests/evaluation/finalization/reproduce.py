"""From the pinned upstream repository run python3 /path/to/bp_fixtures/reproduce.py."""
from pathlib import Path
import json
import sys

sys.path.insert(1,str(Path.cwd()))
from reference import exact
from solver import Host,solve


if __name__=='__main__':
    with Host(expose=False) as host:
        for m in json.loads(Path(__file__).with_name('fixtures.json').read_text()):
            p = exact(m['fs'],m['goal'])
            if p['rational_z']!=m['rational_z'] or p['exact_probability']!=m['exact_probability']:
                raise ValueError('reference mismatch')
            print(m['shard'],m['id'],'exact',p['exact_probability'])
            for mode in ('synchronous','residual'):
                r = solve(host,m['fs'],m['goal'],mode)
                expected = m[mode]
                changed = r['status']!=expected['solver_status'] or (
                    r['score']!=expected['updated_score'] and
                    (None in (r['score'],expected['updated_score']) or
                     abs(r['score']-expected['updated_score'])>1e-8))
                print(mode,r['status'],r['score'],'changed' if changed else 'reproduced')
