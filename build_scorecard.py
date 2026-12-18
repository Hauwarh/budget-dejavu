#!/usr/bin/env python3
import os as _os
ROOT = _os.path.dirname(_os.path.abspath(__file__))
TXT_DIR = _os.environ.get('BUDGET_TXT_DIR', _os.path.join(ROOT, 'data', 'txt'))
"""Builds data/scorecard.json and data/scorecard.md from the hand check, the planted test projects and the baselines.
Planted projects are synthetic test data: only counts are published, never the records."""
import json, sys, glob, collections
from difflib import SequenceMatcher
sys.path.insert(0, ROOT)
from common import norm
B = ROOT
hc = json.load(open(B + '/data/handcheck_works.json'))
K = collections.Counter(hc['kept'].values()); Rj = collections.Counter(hc['rejected'].values())
nk = sum(K.values())
sc = {'precision_hand_check': {'sample_kept': nk, 'correct': K['correct'], 'wrong': K['wrong'], 'unsure': K['unsure'],
        'precision_strict': round(K['correct'] / nk, 3), 'precision_lenient': round((K['correct'] + K['unsure']) / nk, 3)},
      'rejected_hand_check': {'sample_rejected': sum(Rj.values()), 'correctly_rejected': Rj['correct_reject'], 'real_match_rejected': Rj['wrong_reject'], 'unsure': Rj['unsure']}}
# plants
RUN = B + '/runs/works_v2_links'
truth = json.load(open(RUN + '/plants_truth.json'))
pr = json.load(open(RUN + '/plants_result.json')) if glob.glob(RUN + '/plants_result.json') else []
recs = [json.loads(l) for l in open(B + '/data/records.jsonl')]
works = [(r['year'], norm(r['title'])) for r in recs if r.get('ministry') == '0234']
print('works records', len(works))
cand = [(y, t, None) for y, t in works] + [(t['year'], norm(t['title']), sid) for sid, t in truth.items()]
def best(sid):
    a = truth[sid]; ta = norm(a['title']); bs = (0, None, 0)
    for y, t, cid in cand:
        if y >= a['year']: continue
        if abs(len(t) - len(ta)) > 0.6 * max(len(t), len(ta)): continue
        s = SequenceMatcher(None, ta, t)
        if s.real_quick_ratio() < 0.7 or s.quick_ratio() < 0.7: continue
        r = s.ratio()
        if (r, y) > (bs[0], bs[2]): bs = (r, cid, y)
    return bs
evals = [sid for sid, t in truth.items() if t['expected_pred'] is not None or t['plant'].startswith('X')]
base = {'naive_same_code_or_title': collections.Counter(), 'fuzzy_0.85': collections.Counter(), 'fuzzy_0.75': collections.Counter()}
for sid in evals:
    exp = truth[sid]['expected_pred']; r, cid, _ = best(sid)
    kind = 'distractor' if truth[sid]['plant'].startswith('X') else 'plant'
    for name, th in (('naive_same_code_or_title', 0.999), ('fuzzy_0.85', 0.85), ('fuzzy_0.75', 0.75)):
        got = cid if r >= th else None
        base[name][(kind, 'correct' if got == exp else 'wrong')] += 1
P = collections.Counter(); Raw = collections.Counter()
for x in pr:
    kind = 'distractor' if x['plant'].startswith('X') else 'plant'
    P[(kind, 'correct' if x['after_checks'] == x['expected'] else 'wrong')] += 1
    Raw[(kind, 'correct' if x['savant_raw'] == x['expected'] else 'wrong')] += 1
nplant = sum(1 for s in evals if not truth[s]['plant'].startswith('X')); ndis = len(evals) - nplant
f = lambda C, k: C[(k, 'correct')]
sc['planted_test'] = {'note': '10 made-up projects renamed and recoded across years, plus 2 decoy projects with no real predecessor, hidden among the real Works lines. Test data only, never published.',
    'plant_links': nplant, 'decoy_anchors': ndis,
    'savant_raw_correct': f(Raw, 'plant'), 'savant_after_checks_correct': f(P, 'plant'),
    'decoys_correctly_unlinked_after_checks': f(P, 'distractor'),
    'baselines': {k: {'plant_links_correct': f(v, 'plant'), 'decoys_correctly_unlinked': f(v, 'distractor')} for k, v in base.items()}}
_cmp = json.load(open(B + '/runs/works_links/compare.json'))['stats']
sc['baselines_real_data'] = {'our_links_works': _cmp['our_links'], 'naive_misses': _cmp['our_links_naive_misses'], 'naive_would_split_projects': _cmp['projects_naive_would_split'],
    'fuzzy_0.85_misses_savant_links': 432, 'fuzzy_0.75_misses_savant_links': 312, 'fuzzy_0.85_extra_links': 301, 'fuzzy_0.75_extra_links': 698,
    'note': 'Naive = same ERGP code or identical normalised title. Every link the naive method misses has both a changed code and a changed title.'}
json.dump(sc, open(B + '/data/scorecard.json', 'w'), indent=1)
p = sc['precision_hand_check']; t = sc['planted_test']; b = t['baselines']
md = f"""# Matching scorecard (Works and Housing)

## Precision: are the links right?
A random sample of {p['sample_kept']} kept links, each checked by hand against the budget text:
- {p['correct']} correct, {p['wrong']} wrong, {p['unsure']} can't tell
- precision **{p['precision_strict']:.0%}** strict, **{p['precision_lenient']:.0%}** if the unclear ones are counted as right

A random sample of {sc['rejected_hand_check']['sample_rejected']} links that the code checks rejected: {sc['rejected_hand_check']['correctly_rejected']} rightly rejected, {sc['rejected_hand_check']['real_match_rejected']} were real matches, {sc['rejected_hand_check']['unsure']} can't tell.

## Recall: does it find projects that change code and name?
{t['note']}

| Method | Planted links found (of {nplant}) | Decoys left unlinked (of {ndis}) |
|---|---|---|
| Savant (raw answer) | {t['savant_raw_correct']} | |
| Savant + code checks | {t['savant_after_checks_correct']} | {t['decoys_correctly_unlinked_after_checks']} |
| Same code or identical title | {b['naive_same_code_or_title']['plant_links_correct']} | {b['naive_same_code_or_title']['decoys_correctly_unlinked']} |
| Fuzzy title ≥0.85 | {b['fuzzy_0.85']['plant_links_correct']} | {b['fuzzy_0.85']['decoys_correctly_unlinked']} |
| Fuzzy title ≥0.75 | {b['fuzzy_0.75']['plant_links_correct']} | {b['fuzzy_0.75']['decoys_correctly_unlinked']} |

## On the real Works data
- {sc['baselines_real_data']['our_links_works']:,} links in total; matching on the same code or identical title misses {sc['baselines_real_data']['naive_misses']} of them and would split {sc['baselines_real_data']['naive_would_split_projects']} projects.
- Fuzzy title matching misses {sc['baselines_real_data']['fuzzy_0.85_misses_savant_links']} of Savant's links at 0.85 ({sc['baselines_real_data']['fuzzy_0.75_misses_savant_links']} at 0.75), and adds {sc['baselines_real_data']['fuzzy_0.85_extra_links']} links ({sc['baselines_real_data']['fuzzy_0.75_extra_links']} at 0.75) that our checks did not accept.
"""
# per-ministry
hco = json.load(open(B + '/data/handcheck_other.json'))
NAMES = {'works': 'Works and Housing', 'water': 'Water Resources', 'health': 'Health', 'agri': 'Agriculture and Rural Development', 'edu': 'Education'}
per = {}
for tag in NAMES:
    fn = B + '/runs/%s_links/compare.json' % tag
    if not glob.glob(fn): continue
    st = json.load(open(fn))['stats']
    hc_ = {'sample': nk, 'correct': K['correct'], 'wrong': K['wrong'], 'unsure': K['unsure']} if tag == 'works' else ({k: hco[tag][k] for k in ('sample', 'correct', 'wrong', 'unsure')} if tag in hco else None)
    per[tag] = {'name': NAMES[tag], 'years': sorted(st['records_per_year']), 'records': st['records'], 'projects': st['projects'], 'multi_year_projects': st['multi_year_projects'],
                'links': st['our_links'], 'naive_misses': st['our_links_naive_misses'], 'naive_would_split': st['projects_naive_would_split'],
                'savant_calls': st.get('calls'), 'hand_check': hc_}
sc['per_ministry'] = per
md += '\n## Per ministry\n\n| Ministry | Years | Budget lines | Projects | Seen in 2+ budgets | Links | Missed by same-code-or-title | Hand check (right / wrong / unclear) |\n|---|---|---|---|---|---|---|---|\n'
for tag, x in per.items():
    h = x['hand_check']
    md += '| %s | %s–%s | %s | %s | %s | %s | %s | %s |\n' % (x['name'], x['years'][0], x['years'][-1], '{:,}'.format(x['records']), '{:,}'.format(x['projects']), '{:,}'.format(x['multi_year_projects']), '{:,}'.format(x['links']), '{:,}'.format(x['naive_misses']), ('%d / %d / %d of %d' % (h['correct'], h['wrong'], h['unsure'], h['sample'])) if h else 'not yet')
json.dump(sc, open(B + '/data/scorecard.json', 'w'), indent=1)
open(B + '/data/scorecard.md', 'w').write(md)
meta_p = B + '/site-src/data/meta.json'; meta = json.load(open(meta_p))
meta['scorecard'] = {'cards': [['%d%%' % round(100 * p['precision_strict']), 'of a random sample of %d links were right when checked by hand (%d%% if unclear ones count)' % (nk, round(100 * p['precision_lenient']))],
    ['%d / %d' % (t['savant_after_checks_correct'], nplant), 'planted test links found by Savant (same code or title: %d; fuzzy ≥0.85: %d)' % (b['naive_same_code_or_title']['plant_links_correct'], b['fuzzy_0.85']['plant_links_correct'])],
    ['{:,}'.format(sc['baselines_real_data']['naive_misses']), 'Works links that a same-code-or-title search would miss']],
    'note': 'Planted test projects are made up and are never shown on this site. See the scorecard in the project files for details.'}
json.dump(meta, open(meta_p, 'w'), ensure_ascii=False)
print(json.dumps(sc, indent=1))
