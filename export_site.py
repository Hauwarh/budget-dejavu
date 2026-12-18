#!/usr/bin/env python3
import os as _os
ROOT = _os.path.dirname(_os.path.abspath(__file__))
TXT_DIR = _os.environ.get('BUDGET_TXT_DIR', _os.path.join(ROOT, 'data', 'txt'))
"""Enrich project timelines (state, clean display title, same-road 'families') and export compact JSON for the static site.
Usage: export_site.py works water ...   (tags with runs/<tag>_links/projects.json)
Writes site-src/data/<ministry>.json, site-src/data/meta.json, data/projects_all.json"""
import json, sys, re, glob, collections, os, time
from difflib import SequenceMatcher
BASE = ROOT; sys.path.insert(0, BASE)
from common import EXCLUDED_FILES
from common import states_in, mojibake, norm, APP_NAME
MIN = {'0234': 'Works and Housing', '0252': 'Water Resources', '0215': 'Agriculture and Rural Development', '0517': 'Education', '0521': 'Health'}
OUT = BASE + '/site-src/data'; os.makedirs(OUT, exist_ok=True)
def strip_key(t):
    t = mojibake(t).upper()
    t = re.sub(r'C/?\s?N[OP]\.?\s*[0-9A-Z&., ]{3,12}', ' ', t)
    t = re.sub(r'\(?\b(?:KM|CH)\.?\s?[0-9+ .,\-–]+[0-9]\)?', ' ', t)
    return norm(t)
def display_title(tl):
    ts = [mojibake(t['title']) for t in tl if t['title']]
    if not ts: return '(untitled line)'
    if len(ts) == 1: return ts[0]
    best = max(range(len(ts)), key=lambda i: (sum(SequenceMatcher(None, norm(ts[i]), norm(ts[j])).ratio() for j in range(len(ts)) if j != i), tl[i]['year']))
    return ts[best]
STOP = set('CONSTRUCTION REHABILITATION ROAD ROADS STATE STATES PROJECT PHASE SECTION THE AND WITH FOR FEDERAL IN OF TO FROM SPECIAL REPAIRS EMERGENCY INCLUDING WORKS PROCUREMENT SUPPLY INSTALLATION PURCHASE'.split())
meta = {'app_name': APP_NAME, 'generated': time.strftime('%Y-%m-%d %H:%M'), 'ministries': [], 'receipts': {}}

FUND_RE = re.compile(r"NNPC\s+(?:FUNDING|FUNDED|TAX CREDIT|INTERVENTION)|\(\s*NNPC\s*\)|TAX CREDIT(?: SCHEME)?|SUKUK(?: FUND(?:ED|ING)?)?|\bPIDF\b|PRESIDENTIAL INFRASTRUCTURE DEVELOPMENT FUND|BUDGET SUPPORT|\bCONCESSIONED\b|UNDER CONCESSION|\(\s*PPP\s*\)|PUBLIC[- ]PRIVATE PARTNERSHIP\s*\)|MULTILATERAL\s*/\s*BILATERAL(?: FUNDED)?(?: PROJECT)?|(?:CHINA )?EXIM BANK|\bAFDB\b|WORLD BANK(?: ASSISTED| FUNDED| SUPPORTED)?|ISLAMIC (?:DEVELOPMENT )?BANK(?: ASSISTED| FUNDED)?|\bISDB\b|EXTERNALLY FUNDED|LOAN FUNDED", re.I)
def funding_notes(tl):
    out = []
    for t in tl:
        m = FUND_RE.search(t['title'] or '')
        if m: out.append([t['year'], re.sub(r'\s+', ' ', m.group(0)).strip(' ()').upper()])
    return out
allp = []
for tag in sys.argv[1:]:
    RUN = BASE + '/runs/%s_links' % tag
    P = json.load(open(RUN + '/projects.json'))
    mcode = P[0]['ministry']
    for p in P:
        tl = p['timeline']
        p['display_title'] = display_title(tl)
        st = []
        for t in sorted(tl, key=lambda t: -t['year']):
            s = states_in(t['title'])
            if s and s != ['NATIONWIDE']: st = s; break
        if not st:
            for t in tl:
                if states_in(t['title']) == ['NATIONWIDE']: st = ['NATIONWIDE']; break
        p['states'] = st
        p['key'] = strip_key(p['display_title'])
    # families: same road/object, different budget lines (siblings) -> union-find on near-identical stripped titles
    par = list(range(len(P)))
    def f(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    inv = collections.defaultdict(list)
    for i, p in enumerate(P):
        toks = set(re.findall(r'[A-Z]{4,}', p['display_title'].upper())) - STOP
        p['_toks'] = toks
        for w in toks: inv[w].append(i)
    for i, p in enumerate(P):
        if len(p['_toks']) < 3: continue
        cands = collections.Counter()
        for w in p['_toks']:
            if len(inv[w]) <= 40:
                for j in inv[w]:
                    if j > i: cands[j] += 1
        for j, c in cands.items():
            q = P[j]
            if c < 2 or len(q['_toks']) < 3: continue
            if p['states'] != q['states']: continue
            if SequenceMatcher(None, p['key'], q['key']).ratio() >= 0.82: par[f(i)] = f(j)
    fam = collections.defaultdict(list)
    for i in range(len(P)): fam[f(i)].append(i)
    for i, p in enumerate(P):
        g = fam[f(i)]
        p['family'] = [P[j]['project_id'] for j in g if j != i] if len(g) > 1 else []
    # receipts from shard logs
    use = collections.Counter(); secs = []; starts = []; ends = []
    for d in [RUN] + sorted(glob.glob(BASE + '/runs/%s_v*_links' % tag)):
        for fn in glob.glob(d + '/shard*.json') + glob.glob(d + '/old/shard*.json'):
            j = json.load(open(fn))
            if 'content' not in j: continue
            u = j.get('usage') or {}
            use['prompt_tokens'] += u.get('prompt_tokens', 0); use['completion_tokens'] += u.get('completion_tokens', 0)
            use['cached_tokens'] += (u.get('prompt_tokens_details') or {}).get('cached_tokens') or 0
            use['reasoning_tokens'] += (u.get('completion_tokens_details') or {}).get('reasoning_tokens') or 0
            use['calls'] += j.get('calls', 1); secs.append(j.get('seconds') or 0); use['_secsum'] += j.get('seconds_sum') or j.get('seconds') or 0
            if j.get('started'): starts.append(j['started']); ends.append(j['started'] + (j.get('seconds') or 0))
    comp = json.load(open(RUN + '/compare.json'))['stats']
    ctx = open(RUN + '/prompt_context.txt').read()
    _ss = use.pop('_secsum', 0)
    meta['receipts'][mcode] = dict(use, seconds_sum=round(_ss), max_call_seconds=max(secs) if secs else 0,
        context_tokens_per_call=max([(json.load(open(x)).get('usage') or {}).get('prompt_tokens', 0) for x in glob.glob(RUN + '/shard*.json') if 'content' in json.load(open(x))] or [0]),
        records=comp['records'], records_per_year=comp['records_per_year'], projects=comp['projects'], multi_year=comp['multi_year_projects'],
        naive_misses=comp['our_links_naive_misses'], links=comp['our_links'])
    _C = {}
    for _l in open(BASE + '/data/records.jsonl') if 'BASE' in dir() else open(ROOT + '/data/records.jsonl'):
        _r = json.loads(_l)
        if _r['ministry'] == mcode and _r['source_file'] not in EXCLUDED_FILES: _C.setdefault(_r['year'], set()).add(_r['ergp'])
    meta['receipts'][mcode]['codes_carried'] = {'%d-%d' % (a, a + 1): [len(_C.get(a, set()) & _C.get(a + 1, set())), len(_C.get(a + 1, set()))] for a in (2020, 2021, 2022)}
    meta['ministries'].append({'code': mcode, 'name': MIN.get(mcode, mcode), 'file': 'm%s.json' % mcode, 'projects': len(P)})
    rows = []
    docs = meta.setdefault('docs', [])
    def doc(u):
        b = u.split('#')[0]
        if b not in docs: docs.append(b)
        return docs.index(b)
    for p in P:
        tl = p['timeline']
        rows.append({'id': p['project_id'].split('-P')[0][:2] + p['project_id'].split('-P')[1], 'm': mcode, 't': p['display_title'], 's': p['states'], 'f': p['flags'],
            'fam': [x.split('-P')[0][:2] + x.split('-P')[1] for x in p['family']], 'ns': 1 if p.get('naive_would_split') else 0,
            'src': p.get('link_sources', []), 'cf': p.get('link_confidence', []),
            'fn': funding_notes(tl),
            'y': [[t['year'], t['amount'], t['status'] or '', t['ergp'], mojibake(t['title']) if mojibake(t['title']) != p['display_title'] else '', t['pdf_page'], doc(t['source_url']),
                   '%s:%d-%d' % (t['source_file'], t['line_from'], t['line_to'])] for t in tl]})
        if rows[-1]['fn'] and 'funding_note' not in rows[-1]['f']: rows[-1]['f'] = rows[-1]['f'] + ['funding_note']
        allp.append(dict(rows[-1], ministry_tag=tag))
    json.dump(rows, open(OUT + '/m%s.json' % mcode, 'w'), ensure_ascii=False, separators=(',', ':'))
    print(tag, mcode, len(rows), 'families', sum(1 for g in fam.values() if len(g) > 1), 'no state', sum(1 for p in P if not p['states']))
json.dump(meta, open(OUT + '/meta.json', 'w'), indent=1)
json.dump(allp, open(BASE + '/data/projects_all.json', 'w'), ensure_ascii=False)
