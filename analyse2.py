#!/usr/bin/env python3
import os as _os
ROOT = _os.path.dirname(_os.path.abspath(__file__))
TXT_DIR = _os.environ.get('BUDGET_TXT_DIR', _os.path.join(ROOT, 'data', 'txt'))
"""Build cross-year project timelines from Savant anchor links (+ deterministic 2022->2023 ERGP carry-over),
validate everything in code, compare with a naive code/title join, and compute flags.
Usage: analyse2.py <ministry_prefix> <tag>"""
import json, re, sys, collections, glob, os
pref, tag = sys.argv[1], sys.argv[2]
D = ROOT + '/data'; RUN = ROOT + '/runs/%s_links' % tag
R = [json.loads(l) for l in open(D + '/records.jsonl')]
R = [r for r in R if r['ministry'] == pref]
byid = {r['id']: r for r in R}
key2id = {(r['source_file'], r['line']): r['id'] for r in R}
idmap = json.load(open(RUN + '/idmap.json'))
# idmaps written before the 17 Dec parser fix point at records_v1 IDs: translate via (file, line)
if any(v not in byid for v in idmap.values()) or os.path.exists(RUN + '/USES_V1'):
    v1 = {}
    for l in open(D + '/records_v1.jsonl'):
        r = json.loads(l); v1[r['id']] = (r['source_file'], r['line'])
    idmap = {k: key2id.get(v1.get(v)) for k, v in idmap.items()}
sys.path.insert(0, ROOT)
from common import states_in, norm, jacc, flags
from common import EXCLUDED_FILES
GENERIC_RE = re.compile(r'PURCHASE|PROCUREMENT|FURNITURE|FUNITURE|FITTINGS|EQUIPMENT|REAGENT|VEHICLE|COMPUTER|OFFICE|STATIONER|ICT|NETWORK|LIBRARY|BOOKS|GENERATOR|TRAINING|CAPACITY|RENOVATION|REHABILITATION OF (?:OFFICE|BUILDING|STAFF)')
GENERIC_WORDS = set('PURCHASE PROCUREMENT FURNITURE FUNITURE FURNITURES FITTINGS EQUIPMENT EQUIPMENTS MEDICAL REAGENTS CHEMICALS VEHICLE VEHICLES COMPUTER COMPUTERS OFFICE OFFICES STATIONERY SUPPLY INSTALLATION AND WITH FOR THE PROVISION TEACHING RESEARCH DIAGNOSTICS PURPOSES PURPOSE LABORATORY HOSPITAL TRAINING CAPACITY BUILDING STAFF RENOVATION REHABILITATION ACCESSORIES ITEMS VARIOUS OTHER MOTOR UTILITY PLANT MACHINERY'.split())
_n = len(R)
R = [r for r in R if r['source_file'] not in EXCLUDED_FILES]
byid = {r['id']: r for r in R}
_dropped = {k for k, v in idmap.items() if v is not None and v not in byid and not str(v).startswith('TEST')}
idmap = {k: (v if (v in byid or str(v).startswith('TEST')) else None) for k, v in idmap.items()}
print('excluded wrong-year records:', _n - len(R))

RP = RUN + '/repaired_merged.json' if os.path.exists(RUN + '/repaired_merged.json') else RUN + '/repaired.json'
REPAIRED = json.load(open(RP)) if os.path.exists(RP) else None
answers, stats = {}, collections.Counter()
usage = collections.Counter(); secs = []; anchors_all = []
for fn in sorted(glob.glob(RUN + '/shard*.json')):
    j = json.load(open(fn))
    anchors_all += j['anchors']
    if 'content' not in j: stats['shard_failed'] += 1; continue
    secs.append(j['seconds'])
    for k, v in (j.get('usage') or {}).items():
        if isinstance(v, int): usage[k] += v
    usage['cached_tokens'] += ((j.get('usage') or {}).get('prompt_tokens_details') or {}).get('cached_tokens') or 0
    usage['reasoning_tokens'] += ((j.get('usage') or {}).get('completion_tokens_details') or {}).get('reasoning_tokens') or 0
    want = set(j['anchors'])
    for l in j['content'].splitlines():
        p = [x.strip() for x in l.strip().split('|')]
        if len(p) < 2 or p[0] not in idmap: continue
        if p[0] not in want: stats['answer_for_non_anchor'] += 1; continue
        answers[p[0]] = (p[1], p[2] if len(p) > 2 else '')
stats['anchors'] = len(anchors_all); stats['anchors_answered'] = sum(1 for a in anchors_all if a in answers)
if REPAIRED is not None:
    for a, rec in REPAIRED.items():
        if a in answers:
            if rec['shift']: stats['realigned_off_by_one'] += 1
            answers[a] = (rec['pred'], rec['conf'], rec['verdict'])
links = {}  # later_id -> (earlier_id, conf, source)
for a, ans in answers.items():
    e, c = ans[0], ans[1]
    if len(ans) > 2 and ans[2] not in ('ok', 'ok_weak', 'none'): stats['rejected_low_similarity'] += 1; continue
    la = idmap[a]
    if e.upper() == 'NONE': stats['answered_none'] += 1; continue
    if e in _dropped: stats['dropped_link_to_excluded_file'] += 1; continue
    if e not in idmap or idmap[e] is None: stats['rejected_unknown_id'] += 1; continue
    le = idmap[e]
    if byid[le]['year'] >= byid[la]['year']: stats['rejected_not_earlier'] += 1; continue
    if (byid[le].get('mda_name') or '') != (byid[la].get('mda_name') or '') and GENERIC_RE.search(byid[la]['title']) and len(set(re.findall(r'[A-Z]{4,}', byid[la]['title'].upper())) - GENERIC_WORDS) < 2:
        stats['rejected_generic_cross_agency'] += 1; continue
    links[la] = (le, c, 'savant')
codes22 = collections.defaultdict(list)
for r in R:
    if r['year'] == 2022: codes22[r['ergp']].append(r['id'])
for r in R:
    if r['year'] == 2023 and r['ergp'] in codes22 and r['id'] not in links:
        if len(codes22[r['ergp']]) == 1: links[r['id']] = (codes22[r['ergp']][0], 'H', 'code')
        else: stats['code_ambiguous'] += 1
# recovery: anchors Savant left as NONE / rejected -> link by identical normalised title, or same contract number + similar title,
# to a UNIQUE earlier record in the nearest earlier year (plain code; counted separately)
from difflib import SequenceMatcher
def cno(t): return set(re.findall(r'(?:C/?N[PO]\.?|CONTRACT NO\.?)\s*([0-9]{3,5})', t.upper()))
by_title = collections.defaultdict(list); by_cno = collections.defaultdict(list)
for r in R:
    by_title[norm(r['title'])].append(r['id'])
    for c in cno(r['title']): by_cno[c].append(r['id'])
claimed = {le for le, c, s_ in links.values()}
for a, ans in answers.items():
    la = idmap[a]
    if la in links or la not in byid: continue
    ra = byid[la]
    for kind, cands in (('code_exact_title', by_title.get(norm(ra['title']), [])), ('code_contract_no', [i for c in cno(ra['title']) for i in by_cno[c]])):
        cands = [i for i in cands if byid[i]['year'] < ra['year'] and i not in claimed]
        if kind == 'code_contract_no':
            cands = [i for i in cands if SequenceMatcher(None, norm(ra['title']), norm(byid[i]['title'])).ratio() >= 0.5]
        if not cands: continue
        y = max(byid[i]['year'] for i in cands)
        cy = [i for i in cands if byid[i]['year'] == y]
        if len(cy) == 1:
            links[la] = (cy[0], 'code', kind); claimed.add(cy[0]); stats['recovered_' + kind] += 1
            break
# conflicts: an earlier record may have only one successor; keep nearest year, then H>M>L, then title similarity
rank = {'H': 3, 'M': 2, 'L': 1}
claims = collections.defaultdict(list)
for la, (le, c, s) in links.items(): claims[le].append(la)
conflicts = []
for le, las in claims.items():
    if len(las) > 1:
        best = max(las, key=lambda la: (-byid[la]['year'], rank.get(links[la][1], 0), jacc(byid[la]['title'], byid[le]['title'])))
        for la in las:
            if la != best: conflicts.append((le, la)); del links[la]
stats['conflicts_dropped'] = len(conflicts)
stats['links_savant'] = sum(1 for v in links.values() if v[2] == 'savant')
stats['links_by_source'] = dict(collections.Counter(v[2] for v in links.values())); stats['links_code_2022_2023'] = sum(1 for v in links.values() if v[2] == 'code')
# chains
succ = {le: la for la, (le, c, s) in links.items()}
heads = [r['id'] for r in R if r['id'] not in links]
projects = []
for h in heads:
    ids = [h]
    while ids[-1] in succ: ids.append(succ[ids[-1]])
    projects.append(ids)
# naive baseline: union of same ERGP code or identical normalised title, across years
par = {r['id']: r['id'] for r in R}
def f(x):
    while par[x] != x: par[x] = par[par[x]]; x = par[x]
    return x
for keyf in (lambda r: r['ergp'], lambda r: norm(r['title'])):
    g = collections.defaultdict(list)
    for r in R:
        k = keyf(r)
        if k: g[k].append(r['id'])
    for ids in g.values():
        if len({byid[i]['year'] for i in ids}) > 1:
            for i in ids[1:]: par[f(ids[0])] = f(i)
ng = collections.defaultdict(list)
for r in R: ng[f(r['id'])].append(r['id'])
naive_same = lambda a, b: f(a) == f(b)
ours_links = [(le, la) for la, (le, c, s) in links.items()]
missed = [(le, la) for le, la in ours_links if not naive_same(le, la)]
kind = collections.Counter()
for le, la in missed:
    k = []
    if byid[le]['ergp'] != byid[la]['ergp']: k.append('code changed')
    if norm(byid[le]['title']) != norm(byid[la]['title']): k.append('title changed')
    kind[' + '.join(k) or 'same'] += 1
# naive over-merges: naive groups that contain >1 record in the same year
over = [g for g in ng.values() if len(g) > len({byid[i]['year'] for i in g})]
multi_naive = [g for g in ng.values() if len({byid[i]['year'] for i in g}) > 1]
def yrs_span(ids): return len({byid[i]['year'] for i in ids})
out = []
for n, ids in enumerate(projects):
    rs = [byid[i] for i in ids]
    st = collections.OrderedDict()
    for r in rs:
        for s in states_in(r['title']): st[s] = 1
    st = list(st)
    state = 'NOT STATED' if not st else (st[0] if len(st) == 1 else 'MULTI-STATE: ' + '/'.join(st))
    confs = [links[i][1] for i in ids if i in links]
    srcs = [links[i][2] for i in ids if i in links]
    out.append({'project_id': '%s-P%05d' % (tag, n + 1), 'ministry': pref, 'title': rs[-1]['title'], 'state': state,
        'flags': flags(rs), 'link_confidence': confs, 'link_sources': srcs,
        'naive_would_split': any(not naive_same(a, b) for a, b in zip(ids, ids[1:])),
        'total': sum(r['amount'] for r in rs), 'peak': max(r['amount'] for r in rs),
        'min_title_similarity': round(min([jacc(a['title'], b['title']) for a, b in zip(rs, rs[1:])] or [1]), 2),
        'timeline': [{k: r[k] for k in ('id', 'year', 'ergp', 'status', 'amount', 'title', 'mda_name', 'source_file', 'line_from', 'line_to', 'pdf_page', 'source_url')} for r in rs]})
json.dump(out, open(RUN + '/projects.json', 'w'), ensure_ascii=False)
S = dict(stats)
S.update({'records': len(R), 'records_per_year': dict(collections.Counter(r['year'] for r in R)),
    'projects': len(out), 'multi_year_projects': sum(1 for p in out if len(p['timeline']) > 1),
    'year_span_hist': dict(collections.Counter(yrs_span([t['id'] for t in p['timeline']]) for p in out)),
    'naive_multi_year_groups': len(multi_naive), 'naive_groups_with_same_year_duplicates': len(over),
    'our_links': len(ours_links), 'our_links_naive_misses': len(missed), 'naive_miss_kinds': dict(kind),
    'projects_naive_would_split': sum(1 for p in out if p['naive_would_split']),
    'flag_counts': dict(collections.Counter(x for p in out for x in p['flags'])),
    'usage_total': dict(usage), 'call_seconds_sum': round(sum(secs)), 'calls': len(secs), 'max_call_seconds': max(secs) if secs else None})
json.dump({'stats': S, 'missed': missed, 'conflicts': conflicts}, open(RUN + '/compare.json', 'w'), indent=1)
print(json.dumps(S, indent=1))
