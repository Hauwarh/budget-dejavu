(function(){
const C = window.APP_CONFIG;
const $ = s => document.querySelector(s);
const FLAGS = {
  ongoing_3plus: ['Ongoing 3+ years', 'Marked ONGOING in three or more budgets. How far along is the work?'],
  token_allocation: ['Token ₦1M or ₦0', 'Fell to a token ₦1M or ₦0 after real money. Is it paused, finished, or funded another way?'],
  shrunk_90pct: ['Fell 90%+', 'The latest allocation is under a tenth of its peak. What changed?'],
  new_again: ['NEW again', 'Marked NEW after being ONGOING. Is it a fresh contract for the same work?'],
  cost_jump: ['Sudden jump', 'Allocation jumped at least threefold (and by ₦500M+) in one year. Why?'],
  renamed: ['Title reworded', 'The wording changed between years, so a simple title search would lose it.'],
  recoded: ['Code changed', 'The project code changed between years, so a simple code match would lose it.'],
  gap_year: ['Missing a year', 'Disappeared from one budget and came back later.'],
  funding_note: ['Funding note', 'The budget text itself mentions another funding source, which may explain a small allocation.']
};
const QORDER = ['token_allocation','shrunk_90pct','ongoing_3plus','new_again','cost_jump','gap_year','renamed','recoded'];
const W = {token_allocation:4, shrunk_90pct:3, ongoing_3plus:3, new_again:2, cost_jump:2, gap_year:1, renamed:.5, recoded:.5, funding_note:-3};
const TILES = [['SOKOTO',0,1],['ZAMFARA',0,2],['KATSINA',0,3],['JIGAWA',0,4],['YOBE',0,5],['BORNO',0,6],
 ['KEBBI',1,1],['NIGER',1,2],['KADUNA',1,3],['KANO',1,4],['BAUCHI',1,5],['GOMBE',1,6],
 ['KWARA',2,1],['FCT',2,2],['NASARAWA',2,3],['PLATEAU',2,4],['TARABA',2,5],['ADAMAWA',2,6],
 ['OYO',3,0],['OSUN',3,1],['EKITI',3,2],['KOGI',3,3],['BENUE',3,4],
 ['OGUN',4,0],['ONDO',4,1],['EDO',4,2],['ENUGU',4,3],['EBONYI',4,4],
 ['LAGOS',5,0],['DELTA',5,1],['ANAMBRA',5,2],['IMO',5,3],['ABIA',5,4],['CROSS RIVER',5,5],
 ['BAYELSA',6,1],['RIVERS',6,2],['AKWA IBOM',6,3]];
let ALL = [], BYID = {}, META = null, MIN = {}, shown = 40, flagOn = new Set(), stateSel = '';
const naira = n => n >= 1e9 ? '₦' + (n/1e9).toFixed(n >= 1e10 ? 1 : 2).replace(/\.?0+$/,'') + 'bn' : n >= 1e6 ? '₦' + (n/1e6).toFixed(n >= 1e8 ? 0 : 1).replace(/\.0$/,'') + 'M' : '₦' + n.toLocaleString('en-GB');
const full = n => '₦' + n.toLocaleString('en-GB');
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const SMALL = new Set(['of','and','in','the','to','at','along','from','with','on','for','by','or','via','up','into']);
const UP = new Set(['fct','km','ii','iii','iv','vi','lga','nnpc','ferma','surcon','ppp','ict','hq','c/no','c/no.','ch','rhs','lhs','fmwh','uk','phc','nddc']);
const title = t => esc(String(t).toLowerCase().replace(/[a-z0-9\/\.']+/g, (w, i) => UP.has(w) || /^ergp/.test(w) ? w.toUpperCase() : (i > 0 && SMALL.has(w)) ? w : w.charAt(0).toUpperCase() + w.slice(1)));
function score(p){ let s = 0; p.f.forEach(f => s += W[f] || 0); return s + Math.min(peak(p), 5e9) / 2e9 + (years(p).length - 1) * .3; }
const peak = p => Math.max(...p.y.map(r => r[1]));
const last = p => p.y[p.y.length-1][1];
const years = p => [...new Set(p.y.map(r => r[0]))];
function spark(p, w=120, h=44){
  const xs = [2020,2021,2022,2023], mx = peak(p) || 1;
  const pts = p.y.map(r => [6 + (xs.indexOf(r[0])) * (w-12)/3, h-6 - (r[1]/mx) * (h-12)]);
  const d = pts.map((q,i) => (i?'L':'M') + q[0].toFixed(1) + ' ' + q[1].toFixed(1)).join(' ');
  return '<svg viewBox="0 0 '+w+' '+h+'" width="'+w+'" height="'+h+'" aria-hidden="true"><line x1="6" x2="'+(w-6)+'" y1="'+(h-6)+'" y2="'+(h-6)+'" class="c-grid"/>' +
    '<path d="'+d+'" fill="none" class="c-line" stroke-width="2.5" stroke-linejoin="round"/>' + pts.map(q => '<circle cx="'+q[0]+'" cy="'+q[1]+'" r="3" class="c-dot"/>').join('') + '</svg>';
}
function lineSpark(p, cls, w=320, h=64){
  const xs = [2020,2021,2022,2023], mx = peak(p) || 1;
  const pts = p.y.map(r => [8 + (xs.indexOf(r[0])) * (w-16)/3, h-8 - (r[1]/mx) * (h-16)]);
  const d = pts.map((q,i) => (i?'L':'M') + q[0].toFixed(1) + ' ' + q[1].toFixed(1)).join(' ');
  if (pts.length === 1) return '<svg viewBox="0 0 '+w+' '+h+'" aria-hidden="true"><circle cx="'+pts[0][0]+'" cy="'+pts[0][1]+'" r="4" class="c-dot"/></svg>';
  return '<svg viewBox="0 0 '+w+' '+h+'" aria-hidden="true" preserveAspectRatio="none"><path d="'+d+'" fill="none" class="'+cls+'" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>';
}
function delta(p){
  const a = Math.max(p.y[0][1], peak(p)), b = last(p);  // from the highest allocation (usually the first year) to the latest
  if (p.y.length < 2) return naira(a);
  return naira(a) + ' <span class="arrow">→</span> ' + naira(b);
}
const TAGORDER = ['ongoing_3plus','new_again','token_allocation','shrunk_90pct','cost_jump','gap_year','funding_note','renamed','recoded'];
const TAGLABEL = {new_again:'Marked new again'};
function chart(p){
  const w = 360, h = 230, L = 56, R = 26, T = 22, B = 30, xs = [2020,2021,2022,2023], mx = peak(p) || 1;
  const X = y => L + xs.indexOf(y) * (w-L-R)/3, Y = v => T + (1 - v/mx) * (h-T-B);
  let g = '';
  for (let i=0;i<=4;i++){ const v = mx*i/4; g += '<line x1="'+L+'" x2="'+(w-R)+'" y1="'+Y(v)+'" y2="'+Y(v)+'" class="c-grid"/><text x="'+(L-6)+'" y="'+(Y(v)+4)+'" text-anchor="end" font-size="11" class="c-txt">'+naira(v)+'</text>'; }
  xs.forEach(y => g += '<text x="'+X(y)+'" y="'+(h-10)+'" text-anchor="middle" font-size="12" class="c-txt">'+y+'</text>');
  const pts = p.y.map(r => [X(r[0]), Y(r[1]), r]);
  g += '<path d="'+pts.map((q,i)=>(i?'L':'M')+q[0]+' '+q[1]).join(' ')+'" fill="none" class="c-line" stroke-width="3"/>';
  pts.forEach(q => g += '<circle cx="'+q[0]+'" cy="'+q[1]+'" r="5" class="'+(q[2][2]==='NEW'?'c-new':'c-dot')+'"/><text x="'+q[0]+'" y="'+(q[1]-10)+'" text-anchor="middle" font-size="12" font-weight="700" class="c-lbl">'+naira(q[2][1])+'</text>');
  return '<svg viewBox="0 0 '+w+' '+h+'" width="100%" role="img" aria-label="Allocation by year">'+g+'</svg>';
}
function matches(p){
  const q = $('#q').value.trim().toUpperCase();
  if (q && !(p.t.includes(q) || p.y.some(r => r[3].includes(q) || (r[4] && r[4].includes(q))))) return false;
  if ($('#fMin').value && p.m !== $('#fMin').value) return false;
  const st = stateSel || $('#fState').value;
  if (st && !p.s.includes(st)) return false;
  const yr = +$('#fYear').value; if (yr && !p.y.some(r => r[0] === yr)) return false;
  const ss = $('#fStatus').value; if (ss && !p.y.some(r => r[2] === ss)) return false;
  for (const f of flagOn) if (!p.f.includes(f)) return false;
  return true;
}
function card(p){
  const m = MIN[p.m] || p.m, qs = TAGORDER.filter(f => p.f.includes(f)).slice(0,3);
  return '<article class="card" data-id="'+p.id+'"><h3>'+title(p.t)+'</h3><div class="meta">'+(p.s.length?esc(p.s.map(s=>s[0]+s.slice(1).toLowerCase()).join(', ')):'State not stated')+' · '+esc(m)+' · '+years(p).length+' budget'+(years(p).length>1?'s':'')+'</div>' +
    '<div class="delta">'+delta(p)+'</div><div class="spark">'+lineSpark(p,'s-line')+'</div>' +
    '<div class="amts">'+p.y.map(r => '<span title="'+r[2]+'">'+r[0]+': <b>'+naira(r[1])+'</b>'+(r[2]==='NEW'?' (NEW)':'')+'</span>').join(' &nbsp; ')+'</div>' +
    qs.map(f => '<span class="q">'+(TAGLABEL[f]||FLAGS[f][0])+'</span>').join('')+'</article>';
}
const SPOT_ID = 'wo00122';
function renderSpot(){
  const p = BYID[SPOT_ID], el = $('#spot'); if (!p) { el.hidden = true; return; }
  $('#spotTitle').textContent = 'Ilorin–Jebba Road Section I';
  $('#spotAmt').innerHTML = naira(p.y[0][1]) + ' → ' + naira(last(p));
  $('#spotChart').innerHTML = lineSpark(p, 'sp-line', 320, 70);
  const ongoingAll = p.y.every(r => r[2] === 'ONGOING');
  $('#spotTxt').textContent = (ongoingAll ? 'Still marked ONGOING in all ' + ['one','two','three','four'][p.y.length-1] + ' budgets, ' + p.y[0][0] + '–' + p.y[p.y.length-1][0] + '. ' : '') +
    ((p.fn||[]).length ? 'The budget text carries a funding note; see the trail.' : 'The budget lines carry no funding note.') + ' Kwara · Works and Housing.';
  $('#spotBtn').href = '#p/' + p.id;
  el.hidden = false;
}
function activeFilters(){
  let n = 0; ['#fMin','#fState','#fYear','#fStatus'].forEach(s => { if ($(s).value) n++; }); if ($('#fSort').value !== 'score') n++; return n + flagOn.size;
}
function updateFilterCount(){ const n = activeFilters(), c = $('#fCount'); c.hidden = !n; c.textContent = n; }
function renderList(){
  const srt = $('#fSort').value;
  let L = ALL.filter(matches);
  const key = srt === 'peak' ? p => peak(p) : srt === 'drop' ? p => peak(p) - last(p) : srt === 'years' ? p => years(p).length * 1e13 + peak(p) : score;
  L.sort((a,b) => key(b) - key(a));
  $('#count').textContent = L.length.toLocaleString('en-GB') + ' project' + (L.length===1?'':'s') + ' match';
  $('#list').innerHTML = L.slice(0, shown).map(card).join('');
  $('#more').hidden = L.length <= shown;
  renderGrid(); updateFilterCount();
  const filtered = $('#q').value.trim() || activeFilters() || stateSel;
  $('#spot').hidden = !!filtered || !BYID[SPOT_ID];
}
function renderGrid(){
  const cnt = {}; ALL.forEach(p => { if (!p.f.some(f => W[f] >= 3)) return; if ($('#fMin').value && p.m !== $('#fMin').value) return; p.s.forEach(s => cnt[s] = (cnt[s]||0) + 1); });
  const mx = Math.max(1, ...Object.values(cnt));
  $('#grid').innerHTML = TILES.map(([s,r,c]) => { const n = cnt[s]||0, a = .12 + .88*Math.sqrt(n/mx);
    return '<div class="tile'+(stateSel===s?' sel':'')+(a>.55?' hot':'')+'" data-s="'+s+'" style="grid-row:'+(r+1)+';grid-column:'+(c+1)+';--a:'+Math.round(a*100)+'%"><b>'+n+'</b>'+(s==='CROSS RIVER'?'C. River':s==='AKWA IBOM'?'Akwa Ibom':s[0]+s.slice(1).toLowerCase())+'</div>'; }).join('');
}
function projectView(id){
  const p = BYID[id]; if (!p) { location.hash = ''; return; }
  const qs = QORDER.filter(f => p.f.includes(f));
  const fam = (p.fam||[]).map(i => BYID[i]).filter(Boolean);
  const how = p.y.length < 2 ? 'This line appears in one budget only (no earlier or later match was found).' :
    'Linked across years by ' + p.src.map((s,i) => (s==='savant'?'Savant':s==='code'?'the same project code':s==='code_exact_title'?'identical title':'shared contract number') + ' ('+p.y[i][0]+'→'+p.y[i+1][0]+')').join(', ') + '.' + (p.ns ? ' A simple code-or-title match would have split this project.' : '');
  $('#project').innerHTML = '<a href="#" class="back">← Back to all projects</a><h1>'+title(p.t)+'</h1>' +
    '<div class="meta">'+(p.s.length?esc(p.s.join(', ')):'State not stated')+' · Federal Ministry of '+esc(MIN[p.m]||p.m)+'</div>' +
    (qs.length ? '<div class="panel"><b>Questions worth asking</b><ul>'+qs.map(f => '<li>'+FLAGS[f][1]+'</li>').join('')+'</ul><div class="note">These are patterns in published allocations, not findings of wrongdoing. An allocation is what the budget planned, not what was released or spent.</div></div>' : '') +
    ((p.fn||[]).length ? '<div class="panel fundnote"><b>Funding note in the budget text</b><p>'+p.fn.map(x => x[0]+': “'+esc(x[1])+'”').join('<br>')+'</p><div class="note">The budget line itself says this. It may explain why the allocation fell: the money may be coming from somewhere else.</div></div>' : '') +
    '<div class="panel">'+chart(p)+'</div>' +
    '<div class="panel"><table><tr><th>Year</th><th class="num">Allocation</th><th>Status</th><th class="hide-s">Code</th><th>Source</th></tr>' +
    p.y.map(r => '<tr><td>'+r[0]+'</td><td class="num">'+full(r[1])+'</td><td>'+(r[2]||'–')+'</td><td class="code hide-s">'+r[3]+'</td><td><a href="'+META.docs[r[6]]+'#page='+r[5]+'" target="_blank" rel="noopener">PDF p.'+r[5]+'</a></td></tr>' + (r[4] ? '<tr><td></td><td colspan="4" class="note">Title that year: '+title(r[4])+'</td></tr>' : '')).join('') +
    '</table><p class="note">'+how+'</p></div>' +
    (fam.length ? '<div class="panel"><b>Other budget lines for what looks like the same road or object</b><div class="list" style="margin-top:8px">'+fam.map(card).join('')+'</div></div>' : '');
  show('project'); window.scrollTo(0,0);
}
function carryText(){ const r=(META.receipts||{})['0234']; if(!r||!r.codes_carried) return ''; const c=r.codes_carried; return 'In Works and Housing, only '+c['2020-2021'][0]+' of the '+c['2020-2021'][1].toLocaleString('en-GB')+' project codes in 2021 were already there in 2020, and only '+c['2021-2022'][0]+' of '+c['2021-2022'][1].toLocaleString('en-GB')+' in 2022 were there in 2021.'; }
function howView(){
  const R = META.receipts, sc = META.scorecard;
  const rows = Object.entries(R).map(([m,r]) => '<tr><td>'+esc(MIN[m]||m)+'</td><td class="num">'+r.records.toLocaleString('en-GB')+'</td><td class="num">'+(r.context_tokens_per_call/1000).toFixed(0)+'K</td><td class="num">'+r.calls+'</td><td class="num">'+(r.prompt_tokens/1e6).toFixed(1)+'M</td><td class="num hide-s">'+Math.round(100*r.cached_tokens/Math.max(1,r.prompt_tokens))+'%</td><td class="num hide-s">'+Math.round(r.max_call_seconds/60)+' min</td></tr>').join('');
  $('#how').innerHTML = '<h1>How it works</h1><div class="panel"><p><b>The problem.</b> Every year the federal budget lists thousands of projects. Most get a brand-new code each year, and many are reworded, so you cannot follow a project with a search box or a spreadsheet join. '+carryText()+'</p>' +
    '<p><b>What Savant does.</b> For each ministry, every request to SubQ Savant carries <i>every year</i> of that ministry\'s project lines at once (about 270,000 to 540,000 tokens), then asks: for these 250 lines, which line in an earlier year is the same project? Reading everything in one context is what lets it match "Construction of additional lane from Kano Airport roundabout…" (2020) to "Dualization of Kano–Katsina road from Kano Airport roundabout…" (2021) even though the code and the wording both changed.</p>' +
    '<p><b>What code does.</b> Parsing the PDFs, every amount and page number, and the 2022→2023 links where codes stayed the same, are plain code. Every Savant answer is checked: the ID must exist, the echoed title must match, and the two titles must be similar enough. Answers that fail are thrown away.</p></div>' +
    '<div class="panel"><b>Receipts from the actual runs</b><div class="tablewrap"><table><tr><th>Ministry</th><th class="num">Lines</th><th class="num">Context per call</th><th class="num">Calls</th><th class="num">Tokens read</th><th class="num hide-s">From cache</th><th class="num hide-s">Slowest call</th></tr>'+rows+'</table></div></div>' +
    (sc ? '<div class="panel"><b>How accurate is it?</b><div class="stats">'+sc.cards.map(c => '<div class="stat"><div class="big">'+c[0]+'</div><span>'+c[1]+'</span></div>').join('')+'</div><p class="note">'+sc.note+'</p></div>' : '') +
    '<p class="note"><a href="#limits">Read the methods and limits →</a></p>' +
    '<div class="panel anycountry"><b>Run this on any country’s budget</b><p>SubQ Savant is a general long-context model, so it can read any set of budget documents. Nigeria’s 2020–2023 federal budgets are simply the first proof of concept.</p><p>The pipeline is open source. To try it elsewhere, put another country’s, state’s or city’s budget files from several years into the <a href="https://github.com/Hauwarh/budget-dejavu" target="_blank" rel="noopener">GitHub repository</a>, run the same steps (parse the project lines, let Savant link them across years with every year in one context, check each link, then export), and the explorer shows that place’s projects, states or regions, and questions worth asking. It can also suit other multi-year lists where names and codes change, such as aid or NGO project reports and public procurement lists.</p></div>';
  show('how');
}
function limitsView(){
  $('#limits').innerHTML = '<h1>Methods &amp; limits</h1><div class="panel"><ul>' +
  '<li><b>Allocations, not spending.</b> These figures are what the published budget details planned. They do not show what was released, spent or built.</li>' +
  '<li><b>Questions, not accusations.</b> A shrinking allocation can mean the work is nearly finished, that money from earlier years is still being used, or that funding moved elsewhere (for example, some 2023 lines mention NNPC funding).</li>' +
  '<li><b>Documents.</b> 2020 per-ministry files, the 2021 and 2022 approved budget details, and the 2023 Appropriation Act by sector, from budgetoffice.gov.ng. Page headers inside these files are inconsistent (BILL, PROPOSAL, ACT); we call them the published budget details. 2024 is a scanned copy and is not included yet.</li>' +
  '<li><b>Missing 2020 files.</b> For Water Resources, Health, Agriculture and Education, the files the Budget Office lists as 2020 are really other budgets (a 2014 Act, a 2017 proposal and 2022 documents), so we left them out. For those ministries, projects start in 2021.</li>' +
  '<li><b>₦1M placeholders.</b> In 2023, '+ALL.filter(p => p.y.some(y => y[0]===2023 && y[1]===1000000)).length.toLocaleString('en-GB')+' projects here have exactly ₦1,000,000. A round token amount like this usually keeps a project open in the budget while money comes from elsewhere (bonds, tax-credit deals) or while work is paused. The budget text rarely says which, so each one is a question to ask, not an answer.</li>' +
  '<li><b>Matching can be wrong.</b> Every link is checked in code, and we report measured accuracy, but some links will still be wrong and some real repeats are missed. Each figure links to the exact PDF page so you can check it yourself.</li>' +
  '<li><b>State</b> is read from the project title. Some titles name no state, and road names such as Kano–Katsina can be misleading, so treat it as a guide.</li>' +
  '<li><b>Text extraction.</b> Long titles wrap over several lines in the PDFs; occasionally a title picks up words from a neighbouring line.</li></ul></div>';
  show('limits');
}
function show(id){ ['explore','project','how','limits'].forEach(s => $('#'+s).hidden = s !== id); }
function route(){ const h = location.hash.slice(1); if (h.startsWith('p/')) projectView(h.slice(2)); else if (h==='how') howView(); else if (h==='limits') limitsView(); else { show('explore'); renderList(); if (h==='map') { const m = $('#map'); m.open = true; setTimeout(() => m.scrollIntoView({block:'start'}), 30); } else window.scrollTo(0,0); } }
async function init(){
  document.title = C.name; $('#appName').textContent = C.name;
  META = await (await fetch('data/meta.json')).json();
  META.ministries.forEach(m => MIN[m.code] = m.name);
  const parts = await Promise.all(META.ministries.map(m => fetch('data/'+m.file).then(r => r.json())));
  ALL = parts.flat(); ALL.forEach(p => BYID[p.id] = p);
  $('#nProjects').textContent = ALL.length.toLocaleString('en-GB');
  $('#gen').textContent = 'Data built ' + META.generated + '.';
  META.ministries.forEach(m => $('#fMin').insertAdjacentHTML('beforeend', '<option value="'+m.code+'">'+esc(m.name)+'</option>'));
  TILES.map(t=>t[0]).concat(['NATIONWIDE']).sort().forEach(s => $('#fState').insertAdjacentHTML('beforeend', '<option value="'+s+'">'+(s==='FCT'?'FCT (Abuja)':s[0]+s.slice(1).toLowerCase())+'</option>'));
  $('#flagChips').innerHTML = QORDER.concat(['funding_note']).map(f => '<span class="chip" data-f="'+f+'">'+FLAGS[f][0]+'</span>').join('');
  $('#flagChips').onclick = e => { const f = e.target.dataset.f; if (!f) return; flagOn.has(f) ? flagOn.delete(f) : flagOn.add(f); e.target.classList.toggle('on'); shown = 40; renderList(); };
  $('#grid').onclick = e => { const t = e.target.closest('.tile'); if (!t) return; stateSel = stateSel === t.dataset.s ? '' : t.dataset.s; $('#fState').value = stateSel; shown = 40; renderList(); };
  ['#q','#fMin','#fState','#fYear','#fStatus','#fSort'].forEach(s => $(s).addEventListener('input', () => { if (s==='#fState') stateSel = $('#fState').value; shown = 40; renderList(); }));
  $('#more').onclick = () => { shown += 40; renderList(); };
  renderSpot();
  $('#fBtn').onclick = () => { const f = $('#filters'), open = f.hidden; f.hidden = !open; $('#fBtn').setAttribute('aria-expanded', String(open)); };
  $('#fClear').onclick = () => { ['#q','#fMin','#fState','#fYear','#fStatus'].forEach(s => $(s).value = ''); $('#fSort').value = 'score'; stateSel = ''; flagOn.clear(); document.querySelectorAll('#flagChips .chip').forEach(c => c.classList.remove('on')); shown = 40; renderList(); };
  $('#list').onclick = e => { const c = e.target.closest('.card'); if (c) location.hash = 'p/' + c.dataset.id; };
  $('#project').onclick = e => { const c = e.target.closest('.card'); if (c) location.hash = 'p/' + c.dataset.id; };
  window.addEventListener('hashchange', route); route();
}
init().catch(e => { $('#list').innerHTML = '<p>Could not load the data. Open this page through a web server (see README).</p>'; console.error(e); });
})();
