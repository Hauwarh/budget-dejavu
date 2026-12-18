#!/usr/bin/env python3
import os as _os
ROOT = _os.path.dirname(_os.path.abspath(__file__))
TXT_DIR = _os.environ.get('BUDGET_TXT_DIR', _os.path.join(ROOT, 'data', 'txt'))
"""Rank flagged projects across all exported ministries and verify each figure against the extracted source text.
Writes data/top_flags.json"""
import json, sys, re, glob
BASE = ROOT; TXT = TXT_DIR + '/'
meta = json.load(open(BASE + '/site-src/data/meta.json'))
P = []
for m in meta['ministries']: P += json.load(open(BASE + '/site-src/data/' + m['file']))
GEN = re.compile(r'PURCHASE|PROCUREMENT|FURNITURE|CONFERENCE|TRAINING|MEETING|VEHICLE|COMPUTER|OFFICE|CAPACITY|SOLAR STREET|CONSTITUENCY|SENATORIAL')
def score(p):
    yrs = {r[0] for r in p['y']}
    if len(yrs) < 3: return -1
    F = set(p['f']); s = 3*('ongoing_3plus' in F) + 3*('token_allocation' in F) + 2*('shrunk_90pct' in F) + ('new_again' in F)
    if GEN.search(p['t']): s -= 3
    if p.get('fn'): s -= 6  # budget text names another funding source: down-rank
    return s + min(max(r[1] for r in p['y']), 5e9) / 1e9
lines_cache = {}
def src_line(fn, a, b):
    if fn not in lines_cache: lines_cache[fn] = open(TXT + fn, encoding='utf-8', errors='replace').read().split('\n')
    return lines_cache[fn][a-1:b]
def verify(p):
    ok = True; out = []
    for r in p['y']:
        fn, rng = r[7].split(':'); a, b = map(int, rng.split('-'))
        L = src_line(fn, a, b); txt = ' '.join(L)
        amt = '{:,}'.format(r[1])
        good = (r[3] in txt or r[3].replace('ERGP', 'ERGP ') in txt) and (amt in txt or (r[1] == 0 and re.search(r'\s-\s*$|\s0\s*$', txt)))
        ok &= bool(good); out.append({'year': r[0], 'code_and_amount_found_in_source_line': bool(good), 'source_text': re.sub(r'\s+', ' ', txt)[:220]})
    return ok, out
R = sorted([p for p in P if score(p) > 0], key=score, reverse=True)
top = []
for p in R[:int(sys.argv[1]) if len(sys.argv) > 1 else 15]:
    ok, ev = verify(p)
    top.append({'id': p['id'], 'ministry': p['m'], 'title': p['t'], 'states': p['s'], 'flags': p['f'], 'family': p['fam'], 'link_sources': p['src'],
        'timeline': [{'year': r[0], 'amount': r[1], 'status': r[2], 'code': r[3], 'pdf_page': r[5], 'url': meta['docs'][r[6]] + '#page=%d' % r[5], 'text_ref': r[7]} for r in p['y']],
        'funding_note': p.get('fn', []), 'auto_verified': ok, 'evidence': ev})
json.dump(top, open(BASE + '/data/top_flags.json', 'w'), indent=1, ensure_ascii=False)
for t in top:
    print('##', t['id'], t['states'], 'verified' if t['auto_verified'] else 'CHECK', 'FUNDNOTE:%s' % t['funding_note'] if t['funding_note'] else '', '|', t['title'][:90])
    print('   ', ' | '.join('%d %s %s p.%s' % (x['year'], '{:,}'.format(x['amount']), x['status'], x['pdf_page']) for x in t['timeline']))
