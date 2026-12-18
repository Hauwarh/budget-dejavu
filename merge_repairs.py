import os as _os
ROOT = _os.path.dirname(_os.path.abspath(__file__))
TXT_DIR = _os.environ.get('BUDGET_TXT_DIR', _os.path.join(ROOT, 'data', 'txt'))
import json, sys
base, *overs = sys.argv[1:]
B = ROOT + '/runs/%s_links/' % base
m = json.load(open(B + 'repaired.json'))
n = 0
for o in overs:
    x = json.load(open(ROOT + '/runs/%s_links/repaired.json' % o))
    for k, v in x.items():
        if k in m: m[k] = dict(v, source_run=o); n += 1
json.dump(m, open(B + 'repaired_merged.json', 'w'))
print('merged', len(m), 'overridden', n)
