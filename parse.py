#!/usr/bin/env python3
import os as _os
ROOT = _os.path.dirname(_os.path.abspath(__file__))
TXT_DIR = _os.environ.get('BUDGET_TXT_DIR', _os.path.join(ROOT, 'data', 'txt'))
"""Parse capital project lines (ERGP-coded) from pdftotext -layout output of Nigerian
federal budget details, 2020-2023. Plain code, no AI. Output: data/records.jsonl + records.csv"""
import re, os, json, csv, glob
SRC = TXT_DIR
OUT = ROOT + '/data'
os.makedirs(OUT, exist_ok=True)
BASE = 'https://budgetoffice.gov.ng/index.php'
ERGP = re.compile(r'^((?:ERGP|ERPG|[A-Z]{2,6})\s?\d{5,12})\s*(.*?)\s*(?:\b(NEW|ONGOING)\b)?\s+(-|[\d,]+(?:\.\d+)?)\s*$')
CODE_START = re.compile(r'^(?:ERGP|ERPG|[A-Z]{2,6})\s?\d{5,12}\b')
MDA = re.compile(r'^(\d{10})\s+(.+?)(?:\s{2,}.*)?$')
AMT_END = re.compile(r'\s(-|[\d,]{5,})\s*$')

def files():
    out = []
    for p in sorted(glob.glob(SRC + '/2020_*.txt')):
        slug = os.path.basename(p)[5:-4]
        if slug.startswith('2020-') or slug.startswith('highlights'):
            continue
        out.append((2020, p, BASE + '/resources/internal-resources/budget-documents/%s/download' % slug))
    out.append((2021, SRC + '/2021_details.txt', BASE + '/resources/internal-resources/budget-documents/2021-fgn-approved-budget-details/download'))
    out.append((2022, SRC + '/2022_details.txt', BASE + '/resources/internal-resources/budget-documents/mdas-approved-2022-budget-details/download'))
    for p in sorted(glob.glob(SRC + '/2023_*.txt')):
        slug = os.path.basename(p)[5:-4]
        out.append((2023, p, BASE + '/2023-appropriation-act-by-sector/%s/download' % slug))
    return out

def parse(year, path, url, stats):
    recs = []
    text = open(path, encoding='utf-8', errors='replace').read()
    lines = text.split('\n')
    page = 1
    mda_code, mda_name = None, None
    # classify lines
    items = []  # (kind, lineno, page, payload)
    for i, raw in enumerate(lines, 1):
        page += raw.count('\f')
        l = raw.replace('\f', '').rstrip()
        if not l.strip():
            continue
        m = MDA.match(l)
        if m:
            mda_code, mda_name = m.group(1), re.sub(r'\s+', ' ', m.group(2)).strip()
            items.append(('bar', i, page, None)); continue
        if CODE_START.match(l):
            m = ERGP.match(l)
            if not m:
                stats['ergp_unparsed'] += 1
                stats.setdefault('unparsed_examples', []).append('%d:%s:%d %s' % (year, os.path.basename(path), i, l.strip()[:120]))
                items.append(('bar', i, page, None)); continue
            items.append(('rec', i, page, dict(code=m.group(1), text=re.sub(r'\s+', ' ', m.group(2)).strip(),
                status=m.group(3) or '', amt=m.group(4), mda_code=mda_code, mda_name=mda_name)))
            continue
        indent = len(l) - len(l.lstrip())
        if indent >= 8 and not AMT_END.search(l):
            items.append(('txt', i, page, re.sub(r'\s+', ' ', l.strip())))
        else:
            items.append(('bar', i, page, None))
    # assign orphan text lines to records (titles wrap symmetrically around the code line)
    rec_idx = [k for k, it in enumerate(items) if it[0] == 'rec']
    above = {}
    prev = None
    for n, k in enumerate(rec_idx):
        start = rec_idx[n-1] + 1 if n else 0
        gap = items[start:k]
        segs, cur = [], []
        for it in gap:
            if it[0] == 'bar':
                segs.append(cur); cur = None; cur = []
                segs[-1] = segs[-1]
                segs.append('BAR')
            else:
                cur.append(it)
        segs.append(cur)
        has_bar = 'BAR' in segs
        txts = [it for s in segs if s != 'BAR' for it in s]
        if prev is None:
            a = segs[-1] if segs[-1] != 'BAR' else []
            # first record: only take lines right above if code line empty title (heuristic: up to 1-2 lines)
            take = a[-2:] if not items[k][3]['text'] else a[-1:] if False else []
            if not items[k][3]['text']:
                take = a[-1:]
            above[k] = take; prev = k; continue
        pa = len(above[prev])
        if has_bar:
            first = segs[0] if segs[0] != 'BAR' else []
            last = segs[-1] if segs[-1] != 'BAR' else []
            below_prev, above_k = first, last
        else:
            m_ = len(txts)
            b = min(pa, m_)
            below_prev, above_k = txts[:b], txts[b:]
            if not items[k][3]['text'] and not above_k and below_prev:
                # current code line has no title: it must own at least one line above
                above_k = [below_prev[-1]]; below_prev = below_prev[:-1]
        items[prev][3]['below'] = below_prev
        above[k] = above_k
        prev = k
    if prev is not None:
        # trailing lines after last record: take up to len(above)
        tail = []
        for it in items[prev+1:]:
            if it[0] != 'txt': break
            tail.append(it)
        items[prev][3]['below'] = tail[:max(1, len(above[prev]))] if (len(above[prev]) or not items[prev][3]['text']) else []
    for k in rec_idx:
        _, ln, pg, d = items[k]
        parts = [t[3] for t in above.get(k, [])] + ([d['text']] if d['text'] else []) + [t[3] for t in d.get('below', [])]
        title = ' '.join(parts).strip()
        amt = 0 if d['amt'] == '-' else int(float(d['amt'].replace(',', '')))
        lns = [t[1] for t in above.get(k, [])] + [ln] + [t[1] for t in d.get('below', [])]
        recs.append(dict(id='', year=year, mda_code=d['mda_code'], mda_name=d['mda_name'], ministry=(d['mda_code'] or '')[:4],
            ergp=d['code'].replace(' ', ''), title=title, status=d['status'], amount=amt, source_file=os.path.basename(path),
            line=ln, line_from=min(lns), line_to=max(lns), pdf_page=pg, source_url='%s#page=%d' % (url, pg)))
    return recs

stats = {'ergp_unparsed': 0}
allr = []
for y, p, u in files():
    allr += parse(y, p, u, stats)
cnt = {}
for r in allr:
    cnt[r['year']] = cnt.get(r['year'], 0) + 1
    r['id'] = 'R%d-%05d' % (r['year'], cnt[r['year']])  # sequential; v1 kept in records_v1.jsonl
with open(OUT + '/records.jsonl', 'w') as f:
    for r in allr: f.write(json.dumps(r, ensure_ascii=False) + '\n')
with open(OUT + '/records.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(allr[0].keys())); w.writeheader(); w.writerows(allr)
print('records per year', cnt, 'unparsed ERGP lines', stats['ergp_unparsed'])
print('\n'.join(stats.get('unparsed_examples', [])[:15]))
