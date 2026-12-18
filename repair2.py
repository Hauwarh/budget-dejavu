#!/usr/bin/env python3
import os as _os
ROOT = _os.path.dirname(_os.path.abspath(__file__))
TXT_DIR = _os.environ.get('BUDGET_TXT_DIR', _os.path.join(ROOT, 'data', 'txt'))
"""Verify v2 (echo-format) Savant answers in code.
Row: anchor|anchor title fragment|pred ID or NONE|pred title fragment|conf
Checks: (1) anchor fragment matches the anchor's title (else realign within shard by fragment); (2) pred fragment matches the
claimed pred title (else look the fragment up among earlier-year records; unique hit -> corrected, else reject);
(3) anchor-vs-pred title similarity as in repair.py.
Usage: repair2.py <tag>  -> runs/<tag>_links/repaired.json"""
import json, glob, re, sys, collections
from difflib import SequenceMatcher
sys.path.insert(0, ROOT)
from plants import PLANTS, DISTRACTORS
tag = sys.argv[1]
RUN = ROOT + '/runs/%s_links' % tag
idmap = json.load(open(RUN + '/idmap.json'))
R = {}
for l in open(ROOT + '/data/records.jsonl'):
    r = json.loads(l); R[r['id']] = r
truth = json.load(open(RUN + '/plants_truth.json')) if glob.glob(RUN + '/plants_truth.json') else {}
def title(sid):
    if sid in truth: return truth[sid]['title']
    i = idmap.get(sid); return R[i]['title'] if i in R else None
norm = lambda t: re.sub(r'[^A-Z0-9]', '', t.upper())
def words(t): return re.findall(r'[A-Z0-9]+', t.upper())
def frag_ok(frag, t, n):
    fw, tw = words(frag)[:n], words(t)[:n]
    if not fw: return False
    k = min(len(fw), len(tw))
    return sum(1 for a, b in zip(fw[:k], tw[:k]) if a == b or SequenceMatcher(None, a, b).ratio() > 0.75) >= max(1, k - 1)
STOP = set('CONSTRUCTION REHABILITATION ROAD ROADS STATE STATES PROJECT PHASE SECTION ONGOING COMPLETION THE AND WITH FOR FEDERAL IN OF TO FROM SPECIAL REPAIRS EMERGENCY INCLUDING WORKS NO NOS KM CH CONTRACT PROVISION CONSTITUENCY LGA LOCAL GOVERNMENT AREA'.split())
def toks(t): return set(w for w in re.findall(r'[A-Z]{3,}', t.upper()) if w not in STOP)
def cno(t): return set(re.findall(r'(?:C/?N[PO]\.?|CONTRACT NO\.?)\s*([0-9]{3,5})', t.upper()))
by_year = collections.defaultdict(list)
for sid in idmap: by_year[sid[0]].append(sid)
out, st = {}, collections.Counter()
for fn in sorted(glob.glob(RUN + '/shard*.json')):
    j = json.load(open(fn))
    if 'content' not in j: continue
    want = set(j['anchors'])
    for l in j['content'].splitlines():
        p = [x.strip() for x in l.split('|')]
        if len(p) < 5 or p[0] not in want: continue
        a, af, e, ef, conf = p[0], p[1], p[2], p[3], p[4]
        rec = {'pred': e, 'conf': conf, 'shift': 0, 'frag': ef}
        if not frag_ok(af, title(a) or '', 4): st['anchor_echo_mismatch'] += 1; rec['anchor_echo_mismatch'] = True
        if e.upper() == 'NONE': rec['verdict'] = 'none'; st['none'] += 1; out[a] = rec; continue
        if e not in idmap or title(e) is None: rec['verdict'] = 'unknown_id'; st['unknown_id'] += 1; out[a] = rec; continue
        if not frag_ok(ef, title(e), 6):
            cands = [s for L in 'ABC' if L < a[0] for s in by_year[L] if frag_ok(ef, title(s), 6)]
            if len(cands) == 1: rec['pred'] = e = cands[0]; rec['corrected_by_echo'] = True; st['corrected_by_echo'] += 1
            else: rec['verdict'] = 'reject_echo_mismatch'; st['reject_echo_mismatch'] += 1; out[a] = rec; continue
        ta, te = title(a), title(e)
        s = SequenceMatcher(None, norm(ta), norm(te)).ratio()
        A, B = toks(ta), toks(te); ov = len(A & B) / max(1, min(len(A), len(B)))
        rec['sim'] = round(s, 3); rec['overlap'] = round(ov, 2)
        if s >= 0.6 or (cno(ta) & cno(te)): rec['verdict'] = 'ok'
        elif s >= 0.45 and ov >= 0.5: rec['verdict'] = 'ok_weak'
        elif ov >= 0.6 and len(A & B) >= 3: rec['verdict'] = 'ok_weak'   # echo-verified reworded title
        else: rec['verdict'] = 'reject_low_similarity'
        st[rec['verdict']] += 1
        out[a] = rec
json.dump(out, open(RUN + '/repaired.json', 'w'))
print(dict(st))
# planted recall
if truth:
    res = collections.Counter(); rows = []
    for sid, t in truth.items():
        if t['expected_pred'] is None and not t['plant'].startswith('X'): continue
        x = out.get(sid)
        got = x['pred'] if x and x['verdict'] in ('ok', 'ok_weak') else ('NONE' if x else 'MISSING')
        raw = x['pred'] if x else 'MISSING'
        exp = t['expected_pred'] or 'NONE'
        res[('distractor' if t['plant'].startswith('X') else 'plant', 'correct' if got == exp else 'wrong')] += 1
        res[('raw_savant', 'correct' if raw == exp else 'wrong')] += 1
        rows.append({'anchor': sid, 'plant': t['plant'], 'year': t['year'], 'expected': exp, 'savant_raw': raw, 'after_checks': got, 'verdict': x and x['verdict']})
    json.dump(rows, open(RUN + '/plants_result.json', 'w'), indent=1)
    print('PLANTS', dict(res))
