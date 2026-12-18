#!/usr/bin/env python3
"""Retrieval baselines on the 23 planted test links (Works and Housing), same setup as the scorecard baselines.

For each planted later-year line (anchor), rank every line from EARLIER years in the same ministry
(the real Works lines plus the other planted lines, exactly the pool the prompt context contained)
by cosine similarity to the anchor, and take the top-1. A planted link counts as found if the top-1
is the expected predecessor. Decoys (2 lines with no real predecessor) are scored separately.
Planted projects are made-up test data and are never shown on the site.

Usage: python3 eval_retrieval_baseline.py [--embeddings MODEL ...]   (embeddings via OpenRouter; key in OPENROUTER_API_KEY)
"""
import json, math, re, sys, os, collections, urllib.request
from difflib import SequenceMatcher

B = os.path.dirname(os.path.abspath(__file__))
RUN = B + '/runs/works_v2_links'
truth = json.load(open(RUN + '/plants_truth.json'))
YEAR = {'A': 2020, 'B': 2021, 'C': 2022, 'D': 2023}

recs = []  # (sid, year, code, title)
for line in open(RUN + '/prompt_context.txt'):
    parts = line.rstrip('\n').split('|', 5)
    if len(parts) == 6 and re.fullmatch(r'[ABCD]\d+', parts[0]):
        recs.append((parts[0], YEAR[parts[0][0]], parts[1], parts[5]))
byid = {r[0]: r for r in recs}
print('context records', len(recs), 'planted lines in context', sum(1 for r in recs if r[0] in truth))

evals = [sid for sid, t in truth.items() if t['expected_pred'] is not None or t['plant'].startswith('X')]
plants = [s for s in evals if not truth[s]['plant'].startswith('X')]
decoys = [s for s in evals if truth[s]['plant'].startswith('X')]
print('planted links', len(plants), 'decoys', len(decoys))

def earlier(sid):
    y = truth[sid]['year']
    return [r for r in recs if r[1] < y]

tok = lambda s: re.findall(r'[a-z0-9]+', s.lower().replace('-', ' ').replace('/', ' '))
docs = [tok(r[3]) for r in recs]
df = collections.Counter(w for d in docs for w in set(d))
N = len(docs)
idf = {w: math.log((1 + N) / (1 + c)) + 1 for w, c in df.items()}
def tfidf(tokens):
    tf = collections.Counter(tokens)
    v = {w: c * idf.get(w, math.log(1 + N) + 1) for w, c in tf.items()}
    n = math.sqrt(sum(x * x for x in v.values())) or 1.0
    return {w: x / n for w, x in v.items()}
VEC = {r[0]: tfidf(d) for r, d in zip(recs, docs)}
def cos_sparse(a, b):
    if len(a) > len(b): a, b = b, a
    return sum(x * b.get(w, 0.0) for w, x in a.items())

def rank(sid, score):
    cands = earlier(sid)
    return sorted(((score(sid, c[0]), c[1], c[0]) for c in cands), key=lambda x: (-x[0], -x[1]))

results = {'setup': {'context_records': len(recs), 'planted_links': len(plants), 'decoys': len(decoys),
    'candidate_pool': 'all earlier-year Works and Housing lines in the Savant prompt context, including planted lines',
    'rule': 'top-1 by cosine similarity; ties broken toward the more recent year'}, 'methods': {}}

def evaluate(name, score):
    rows = []; ok = 0; top3 = 0
    for sid in plants:
        rk = rank(sid, score)
        top = rk[0][2]
        hit = top == truth[sid]['expected_pred']
        ok += hit
        top3 += truth[sid]['expected_pred'] in [x[2] for x in rk[:3]]
        rows.append({'anchor': sid, 'plant': truth[sid]['plant'], 'year': truth[sid]['year'], 'title': truth[sid]['title'],
                     'expected': truth[sid]['expected_pred'], 'expected_title': byid[truth[sid]['expected_pred']][3],
                     'top1': top, 'top1_title': byid[top][3], 'top1_score': round(rk[0][0], 4), 'correct': hit})
    drows = []
    for sid in decoys:
        rk = rank(sid, score)
        drows.append({'anchor': sid, 'plant': truth[sid]['plant'], 'title': truth[sid]['title'], 'top1': rk[0][2],
                      'top1_title': byid[rk[0][2]][3], 'top1_score': round(rk[0][0], 4)})
    results['methods'][name] = {'planted_links_found_top1': ok, 'of': len(plants), 'expected_in_top3': top3,
                                'rows': rows, 'decoys': drows}
    print(name, 'top1', ok, '/', len(plants), ' top3', top3)
    return ok

evaluate('tfidf_word_cosine', lambda a, b: cos_sparse(VEC[a], VEC[b]))

norm = lambda t: re.sub(r'[^A-Z0-9]', '', t.upper())
fz = {}
for sid in evals:
    ta = norm(truth[sid]['title']); best = (0, None, 0)
    for c in earlier(sid):
        t = norm(c[3])
        if abs(len(t) - len(ta)) > 0.6 * max(len(t), len(ta)): continue
        s = SequenceMatcher(None, ta, t)
        if s.real_quick_ratio() < 0.7 or s.quick_ratio() < 0.7: continue
        r = s.ratio()
        if (r, c[1]) > (best[0], best[2]): best = (r, c[0], c[1])
    fz[sid] = best
for name, th in (('fuzzy_0.85_reference', 0.85), ('fuzzy_0.75_reference', 0.75)):
    ok = sum(1 for s in plants if fz[s][0] >= th and fz[s][1] == truth[s]['expected_pred'])
    results['methods'][name] = {'planted_links_found': ok, 'of': len(plants)}
    print(name, ok)
ok = sum(1 for s in plants if fz[s][1] == truth[s]['expected_pred'])
results['methods']['fuzzy_top1_no_threshold_reference'] = {'planted_links_found': ok, 'of': len(plants)}
print('fuzzy top1 no threshold', ok)

if '--embeddings' in sys.argv:
    key = os.environ.get('OPENROUTER_API_KEY')
    cache_dir = B + '/data/embedding_cache'; os.makedirs(cache_dir, exist_ok=True)
    models = sys.argv[sys.argv.index('--embeddings') + 1:] or ['openai/text-embedding-3-small']
    for model in models:
        cf = cache_dir + '/' + model.replace('/', '_') + '.json'
        cache = json.load(open(cf)) if os.path.exists(cf) else {}
        need = [r for r in recs if r[0] not in cache]
        for i in range(0, len(need), 64):
            batch = need[i:i + 64]
            body = json.dumps({'model': model, 'input': [r[3].strip() or '(blank title)' for r in batch]}).encode()
            req = urllib.request.Request('https://openrouter.ai/api/v1/embeddings', data=body,
                  headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
            resp = None
            for attempt in range(5):
                try:
                    resp = json.load(urllib.request.urlopen(req, timeout=120)); break
                except Exception as e:
                    print('retry', e); import time; time.sleep(3)
            if resp is None or 'data' not in resp:
                print('embedding failed', model, str(resp)[:300]); break
            for r, e in zip(batch, sorted(resp['data'], key=lambda d: d['index'])):
                v = e['embedding']; n = math.sqrt(sum(x * x for x in v)) or 1
                cache[r[0]] = [x / n for x in v]
            print(model, 'embedded', min(i + 64, len(need)), '/', len(need), flush=True)
        json.dump(cache, open(cf, 'w'))
        if all(r[0] in cache for r in recs):
            evaluate('dense_' + model.replace('/', '_'), lambda a, b: sum(x * y for x, y in zip(cache[a], cache[b])))

json.dump(results, open(B + '/retrieval_baseline_results.json', 'w'), indent=1)
print('saved retrieval_baseline_results.json')
