"""Fuzzy-title baseline: for each record, link to the most similar earlier-year record in the same ministry
(difflib ratio on normalised titles >= threshold), then compare with our pipeline links."""
import json, sys, collections, re
from difflib import SequenceMatcher
pref, tag = sys.argv[1], sys.argv[2]
thr = float(sys.argv[3]) if len(sys.argv) > 3 else 0.85
norm = lambda t: re.sub(r'[^A-Z0-9]', '', t.upper())
R = [json.loads(l) for l in open('data/records.jsonl')]
R = [r for r in R if r['ministry'] == pref]
byid = {r['id']: r for r in R}
years = collections.defaultdict(list)
for r in R: years[r['year']].append(r)
STOP = set('CONSTRUCTION REHABILITATION ROAD ROADS STATE STATES PROJECT PHASE SECTION THE AND WITH FOR FEDERAL IN OF TO FROM SPECIAL REPAIRS EMERGENCY INCLUDING WORKS'.split())
inv = collections.defaultdict(set)
for r in R:
    r['n'] = norm(r['title'])
    for w in set(re.findall(r'[A-Z]{4,}', r['title'].upper())) - STOP: inv[(r['year'], w)].add(r['id'])
fz = {}
for r in R:
    best, bs = None, 0
    for y in range(r['year'] - 1, 2019, -1):
        cands = set()
        for w in set(re.findall(r'[A-Z]{4,}', r['title'].upper())) - STOP: cands |= inv[(y, w)]
        for i in cands:
            s = SequenceMatcher(None, r['n'], byid[i]['n']).ratio()
            if s > bs: bs, best = s, i
        if best and bs >= thr: break
    if best and bs >= thr: fz[r['id']] = best
P = json.load(open('runs/%s_links/projects.json' % tag))
ours = {}
for p in P:
    tl = p['timeline']
    for a, b, src in zip(tl, tl[1:], p['link_sources']): ours[b['id']] = (a['id'], src)
res = collections.Counter()
for later, (earlier, src) in ours.items():
    hit = fz.get(later) == earlier
    res[(src, 'fuzzy_same' if hit else 'fuzzy_miss')] += 1
extra = sum(1 for l, e in fz.items() if l in byid and ours.get(l, (None,))[0] != e)
print('threshold', thr, 'fuzzy links', len(fz))
for k, v in sorted(res.items()): print(k, v)
print('fuzzy links not in our pipeline', extra)
