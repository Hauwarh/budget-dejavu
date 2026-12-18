#!/usr/bin/env python3
import os as _os
ROOT = _os.path.dirname(_os.path.abspath(__file__))
TXT_DIR = _os.environ.get('BUDGET_TXT_DIR', _os.path.join(ROOT, 'data', 'txt'))
"""Cross-year linking with SubQ Savant, v2 (echo format so code can verify every answer).
Every call carries the ministry's FULL four-year record set; it answers the predecessor of one shard of anchors.
Answer format: <anchor ID>|<first 4 words of anchor title>|<earlier ID or NONE>|<first 6 words of earlier title or ->|<H/M/L>
Usage: savant_links2.py <ministry_prefix> <tag> [--shards 10,16] [--size 250] [--workers 5] [--plants] [--base-tag works]
--plants inserts synthetic TEST projects (plants.py) into the context and their later-year records as extra anchors.
--shards with --base-tag reuses the anchor ordering of an earlier run so shard numbers match."""
import json, os, sys, time, random, requests, argparse, concurrent.futures as cf
ap = argparse.ArgumentParser(); ap.add_argument('pref'); ap.add_argument('tag')
ap.add_argument('--shards', default=''); ap.add_argument('--size', type=int, default=250); ap.add_argument('--workers', type=int, default=5)
ap.add_argument('--plants', action='store_true'); ap.add_argument('--split', default=''); ap.add_argument('--exclude-bad', action='store_true'); ap.add_argument('--max-tokens', type=int, default=100000); ap.add_argument('--effort', default='')
a = ap.parse_args()
BASE = ROOT; D = BASE + '/data'; RUN = BASE + '/runs/%s_links' % a.tag; os.makedirs(RUN, exist_ok=True)
R = [json.loads(l) for l in open(D + '/records.jsonl')]
R = [r for r in R if r['ministry'] == a.pref]
if a.exclude_bad:
    sys.path.insert(0, BASE); from common import EXCLUDED_FILES
    R = [r for r in R if r['source_file'] not in EXCLUDED_FILES]
L = {2020: 'A', 2021: 'B', 2022: 'C', 2023: 'D'}
short, rev, cnt = {}, {}, {}
blocks = {y: [] for y in L}
for r in R:
    cnt[r['year']] = cnt.get(r['year'], 0) + 1
    sid = '%s%d' % (L[r['year']], cnt[r['year']])
    short[sid] = r['id']; rev[r['id']] = sid
    blocks[r['year']].append('%s|%s|%s|%s|%s|%s' % (sid, r['ergp'], r['status'] or '-', r['amount'], r['mda_name'] or '', r['title']))
codes22 = {r['ergp'] for r in R if r['year'] == 2022}
anchors = [rev[r['id']] for r in R if r['year'] in (2021, 2022) or (r['year'] == 2023 and r['ergp'] not in codes22)]
if not any(r['year'] == 2020 for r in R): anchors = [x for x in anchors if not x.startswith('B')]  # no earlier year for 2021 lines
plant_anchors = []
if a.plants:
    sys.path.insert(0, BASE); from plants import PLANTS, DISTRACTORS
    rnd = random.Random(7); truth = {}
    mda = R[0]['mda_name']
    for pid, chain in PLANTS + DISTRACTORS:
        prev = None
        for (y, code, st, amt, title) in chain:
            cnt[y] += 1; sid = '%s%d' % (L[y], cnt[y]); tid = 'TEST-%s-%d' % (pid, y)
            short[sid] = tid
            blocks[y].insert(rnd.randrange(len(blocks[y]) + 1), '%s|%s|%s|%s|%s|%s' % (sid, code, st, amt, mda, title))
            if y > 2020 or prev is not None:
                if y > min(c[0] for c in chain) or pid.startswith('X'): plant_anchors.append(sid)
            truth[sid] = {'plant': pid, 'year': y, 'expected_pred': prev, 'title': title}
            prev = sid
    json.dump(truth, open(RUN + '/plants_truth.json', 'w'), indent=1)
json.dump(short, open(RUN + '/idmap.json', 'w'))
body = ''
for y in L:
    if blocks[y]:
        body += '\n=== %d CAPITAL PROJECT LINES (%d records) ===\n' % (y, len(blocks[y])) + '\n'.join(blocks[y]) + '\n'
instr = """You are tracing Nigerian federal capital budget lines across budget years 2020-2023 for one ministry.
Each record: ID|ERGP code|status (NEW/ONGOING)|amount in naira|agency|project title. ID letters: A=2020, B=2021, C=2022, D=2023.
The same real project often reappears in later years, but its ERGP code is usually re-assigned each year, its title may be reworded, shortened, extended, or have a contract number (C/NO.) or location detail added/dropped, and its amount changes. Different phases/sections/lots of the same road are DIFFERENT projects. Generic items (office furniture, vehicles, ICT, conferences) should only be linked if the wording clearly refers to the same thing (same agency and object).

TASK: for EACH anchor ID listed at the end, find the record of the SAME project in the most recent EARLIER year in which it appears (look first in the previous year, then earlier years). Answer one line per anchor, in the given order, in exactly this format:
<anchor ID>|<first 4 words of the anchor's title>|<earlier ID or NONE>|<first 6 words of the earlier record's title, or - if NONE>|<H, M or L confidence>
Copy the title words exactly as they appear in the data. Use only IDs that exist in the data. Never invent IDs. Answer every anchor. After the last anchor write END."""
open(RUN + '/prompt_context.txt', 'w').write(instr + '\n' + body)
n = (len(anchors) + a.size - 1) // a.size
shards = [int(x) for x in a.shards.split(',')] if a.shards else list(range(n))
shard_anchors = {k: anchors[k*a.size:(k+1)*a.size] for k in shards}
if plant_anchors:  # spread planted anchors over the shards being run, at random positions
    rnd = random.Random(11)
    for i, sid in enumerate(plant_anchors):
        k = shards[i % len(shards)]; lst = shard_anchors[k]; lst.insert(rnd.randrange(len(lst) + 1), sid)
json.dump({'shards': shards, 'plant_anchors': plant_anchors}, open(RUN + '/runinfo.json', 'w'))
def done(j):
    if j.get('http_status') != 200: return False
    ans = {l.strip().split('|')[0] for l in j.get('content', '').splitlines() if '|' in l}
    return all(x in ans for x in j['anchors'])
SPLIT = [int(x) for x in a.split.split(',')] if a.split else []
def call(item):
    k, part = item if isinstance(item, tuple) else (item, None)
    shard = shard_anchors[k]
    fn = '%s/shard%03d.json' % (RUN, k)
    if part is not None:
        h = (len(shard) + 1) // 2; shard = shard[:h] if part == 0 else shard[h:]
        fn = '%s/part%03d_%d.json' % (RUN, k, part)
    if os.path.exists(fn):
        j = json.load(open(fn))
        if done(j): return j
    msgs = [{'role': 'system', 'content': instr}, {'role': 'user', 'content': body + '\n\nANCHORS (%d): %s\n\nAnswer every anchor now.' % (len(shard), ','.join(shard))}]
    j = {}
    for attempt in range(10):
        t0 = time.time()
        try:
            payload = {'model': 'subq-savant-1.4', 'messages': msgs, 'max_tokens': a.max_tokens, 'prompt_cache_key': 'bdv-' + a.tag, 'stream': True, 'stream_options': {'include_usage': True}}
            if a.effort: payload['reasoning_effort'] = a.effort
            resp = requests.post('https://api.subq.ai/v1/chat/completions', headers={'Authorization': 'Bearer ' + os.environ['SUBQ_API_KEY'], 'x-session-id': 'bdv-' + a.tag}, json=payload, timeout=(60, 900), stream=True)
            j = {'shard': k, 'anchors': shard, 'http_status': resp.status_code, 'attempt': attempt, 'started': t0}
            if resp.status_code == 200:
                out, usage, fin = [], None, None
                for line in resp.iter_lines():
                    if not line or not line.startswith(b'data:'): continue
                    dd = line[5:].strip()
                    if dd == b'[DONE]': break
                    try: q = json.loads(dd)
                    except Exception: continue
                    if q.get('usage'): usage = q['usage']
                    for ch in q.get('choices', []):
                        c = (ch.get('delta') or {}).get('content')
                        if c: out.append(c)
                        if ch.get('finish_reason'): fin = ch['finish_reason']
                j.update({'usage': usage, 'content': ''.join(out), 'finish': fin, 'seconds': round(time.time() - t0, 1)})
                json.dump(j, open(fn, 'w'))
                if done(j): return j
                j['error'] = 'incomplete answers'
            else:
                j['error'] = resp.text[:300]
        except Exception as e:
            j = {'shard': k, 'anchors': shard, 'http_status': -1, 'error': str(e)[:300], 'seconds': round(time.time() - t0, 1)}
        json.dump(j, open(fn + '.err', 'w'))
        time.sleep(30 * (attempt + 1) + random.random() * 20)
    return j
print('records', len(R), 'anchors', len(anchors), 'shards to run', shards, 'plant anchors', len(plant_anchors), flush=True)
t0 = time.time()
with cf.ThreadPoolExecutor(a.workers) as ex:
    items = [x for k in shards for x in ([(k, 0), (k, 1)] if k in SPLIT else [k])]
    for j in ex.map(call, items):
        print(time.strftime('%H:%M:%S'), 'shard', j.get('shard'), j.get('http_status'), j.get('seconds'), (j.get('usage') or {}).get('prompt_tokens'), (j.get('usage') or {}).get('completion_tokens'), (j.get('error') or '')[:150], flush=True)
for k in SPLIT:
    ps = ['%s/part%03d_%d.json' % (RUN, k, p) for p in (0, 1)]
    if not all(os.path.exists(p) for p in ps): continue
    J = [json.load(open(p)) for p in ps]
    if not all(done(j) for j in J): continue
    U = {'prompt_tokens': 0, 'completion_tokens': 0, 'prompt_tokens_details': {'cached_tokens': 0}, 'completion_tokens_details': {'reasoning_tokens': 0}}
    for j in J:
        u = j.get('usage') or {}
        U['prompt_tokens'] += u.get('prompt_tokens', 0); U['completion_tokens'] += u.get('completion_tokens', 0)
        U['prompt_tokens_details']['cached_tokens'] += (u.get('prompt_tokens_details') or {}).get('cached_tokens', 0)
        U['completion_tokens_details']['reasoning_tokens'] += (u.get('completion_tokens_details') or {}).get('reasoning_tokens', 0)
    M = {'shard': k, 'anchors': shard_anchors[k], 'http_status': 200, 'attempt': 0, 'started': min(j['started'] for j in J), 'usage': U,
         'content': '\n'.join(j['content'].strip() for j in J), 'finish': 'stop', 'seconds': max(j['seconds'] for j in J), 'calls': 2, 'seconds_sum': sum(j['seconds'] for j in J), 'split': True}
    json.dump(M, open('%s/shard%03d.json' % (RUN, k), 'w')); print('merged split shard', k, flush=True)
print('total wall seconds', round(time.time() - t0, 1), flush=True)
