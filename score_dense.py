import json
d=json.load(open('results/retrieval_baseline_results.json'))
truth=json.load(open('runs/works_v2_links/plants_truth.json'))
YEAR={'A':2020,'B':2021,'C':2022,'D':2023}
import re
recs=[]
for line in open('runs/works_v2_links/prompt_context.txt'):
    p=line.rstrip('\n').split('|',5)
    if len(p)==6 and re.fullmatch(r'[ABCD]\d+', p[0]): recs.append((p[0], YEAR[p[0][0]], p[5]))
byid={r[0]:r for r in recs}
plants=[s for s,t in truth.items() if t['expected_pred'] is not None and not t['plant'].startswith('X')]
decoys=[s for s,t in truth.items() if t['plant'].startswith('X')]
for model in ['openai_text-embedding-3-small','google_gemini-embedding-001']:
    c=json.load(open('data/embedding_cache/%s.json'%model))
    missing=[r[0] for r in recs if r[0] not in c]
    if missing:
        print(model,'incomplete, missing',len(missing)); continue
    ok=0; top3=0; rows=[]
    for sid in plants:
        y=truth[sid]['year']; a=c[sid]
        sc=sorted(((sum(x*z for x,z in zip(a,c[r[0]])), r[1], r[0]) for r in recs if r[1]<y), key=lambda x:(-x[0],-x[1]))
        hit=sc[0][2]==truth[sid]['expected_pred']; ok+=hit
        top3+=truth[sid]['expected_pred'] in [x[2] for x in sc[:3]]
        rows.append({'anchor':sid,'plant':truth[sid]['plant'],'year':y,'title':truth[sid]['title'],'expected':truth[sid]['expected_pred'],'expected_title':byid[truth[sid]['expected_pred']][2],'top1':sc[0][2],'top1_title':byid[sc[0][2]][2],'top1_score':round(sc[0][0],4),'correct':hit})
    dr=[]
    for sid in decoys:
        y=truth[sid]['year']; a=c[sid]
        sc=sorted(((sum(x*z for x,z in zip(a,c[r[0]])), r[1], r[0]) for r in recs if r[1]<y), key=lambda x:(-x[0],-x[1]))
        dr.append({'anchor':sid,'title':truth[sid]['title'],'top1':sc[0][2],'top1_title':byid[sc[0][2]][2],'top1_score':round(sc[0][0],4)})
    d['methods']['dense_'+model]={'planted_links_found_top1':ok,'of':len(plants),'expected_in_top3':top3,'rows':rows,'decoys':dr,'embedding_source':'OpenRouter embeddings API'}
    print(model,'top1',ok,'/',len(plants),'top3',top3)
    for r in rows:
        if not r['correct']: print('  MISS',r['plant'],r['year'],'|',r['title'][:50],'=>',r['top1_title'][:55])
    for r in dr: print('  decoy',r['top1_score'],r['title'][:45],'=>',r['top1_title'][:50])
json.dump(d,open('results/retrieval_baseline_results.json','w'),indent=1)
