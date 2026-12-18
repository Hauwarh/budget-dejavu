import re
APP_NAME = 'Budget Déjà Vu'   # working name; change here only (site config reads site-src/config.js)
STATES = ['ABIA','ADAMAWA','AKWA IBOM','ANAMBRA','BAUCHI','BAYELSA','BENUE','BORNO','CROSS RIVER','DELTA','EBONYI','EDO','EKITI','ENUGU','GOMBE','IMO','JIGAWA','KADUNA','KANO','KATSINA','KEBBI','KOGI','KWARA','LAGOS','NASARAWA','NIGER','OGUN','ONDO','OSUN','OYO','PLATEAU','RIVERS','SOKOTO','TARABA','YOBE','ZAMFARA']
FIX = [('AKWA-IBOM','AKWA IBOM'),('AKWA- IBOM','AKWA IBOM'),('AKWA IBOM','AKWA IBOM'),('NASSARAWA','NASARAWA'),('CROSS-RIVER','CROSS RIVER'),('NIGERA ','NIGER '),('LEGOS','LAGOS'),('BORNU','BORNO'),('ADAMAWA','ADAMAWA'),('FCT-ABUJA','FCT'),('F.C.T','FCT')]
SP = '(?:' + '|'.join(s.replace(' ', r'\s+') for s in sorted(STATES, key=len, reverse=True)) + ')'
EXPLICIT = re.compile(r'\b(' + SP + r'(?:\s*(?:/|,|&|AND)\s*' + SP + r')*)\s+STATES?\b(?!\s*BORDER)(?!\s*S/B)')
PAREN = re.compile(r'\(\s*(' + SP + r')\s*\)')
def mojibake(t):
    t = re.sub(r'(?:[\u00a0-\u00ff\u0152\u0153\u0160\u0161\u0178\u017d\u017e\u0192\u02c6\u02dc\u2013-\u2022\u2026\u2030\u2039\u203a\u20ac\u2122]\s?){2,}', ' - ', t)
    t = t.replace('\u2013', '-').replace('\u2014', '-').replace('\u201c', '"').replace('\u201d', '"').replace('\u2019', "'")
    return re.sub(r'\s+', ' ', re.sub(r'(\s-\s)+', ' - ', t)).strip()
def states_in(title):
    t = mojibake(title).upper()
    for a, b in FIX: t = t.replace(a, b)
    t = re.sub(r'\s+', ' ', t)
    t = re.sub(r'KATSINA[- ]ALA', 'KATSINAALA (BENUE)', t)
    t = re.sub(r'NIGER[- ]DELTA', 'NIGERDELTA', t)
    found = []
    for m in EXPLICIT.finditer(t):
        # skip '<X> STATE BORDER' / 'X S/B' (a border point, not the location)
        for s in STATES:
            if re.search(r'\b' + s + r'\b', m.group(1)) and s not in found: found.append(s)
    for m in PAREN.finditer(t):
        s = re.sub(r'\s+', ' ', m.group(1))
        if s not in found: found.append(s)
    if found: return found
    if re.search(r'\bFCT\b', t) or re.search(r'(?<![-/])\bABUJA\b(?!\s*-)', t): found.append('FCT')
    # bare state names only when not part of a hyphenated road name (KANO-KATSINA) and for unambiguous names
    AMBIG = {'NIGER','DELTA','RIVERS','PLATEAU','LAGOS','BENUE','CROSS RIVER','KANO','KATSINA','KADUNA','SOKOTO','GOMBE','BAUCHI','YOLA','IMO','EDO','OYO','ONDO','KEBBI','ENUGU','KOGI','OSUN','OGUN','JIGAWA','ZAMFARA','EKITI'}
    for s in STATES:
        if s in AMBIG: continue
        if re.search(r'(?<![-/])\b' + s + r'\b(?!\s*-)', t) and s not in found: found.append(s)
    if not found:  # fallback: state names inside hyphenated road names (LAGOS-BADAGRY), ABUJA-x -> FCT
        if re.search(r'\bABUJA\b', t): found.append('FCT')
        for s in STATES:
            if re.search(r'\b' + s + r'\b', t) and s not in found: found.append(s)
    if not found and re.search(r'NATION ?WIDE|36 STATES|ALL STATES|GEO-?POLITICAL ZONES', t): return ['NATIONWIDE']
    return found
def norm(t): return re.sub(r'[^A-Z0-9]', '', t.upper())
def words(t): return set(re.findall(r'[A-Z]{3,}', t.upper()))
def jacc(a, b):
    A, B = words(a), words(b)
    return len(A & B) / max(1, len(A | B))
def flags(rs):
    F = []
    yrs = [r['year'] for r in rs]
    if len({r['year'] for r in rs if r['status'] == 'ONGOING'}) >= 3: F.append('ongoing_3plus')
    amts = [r['amount'] for r in rs]; peak = max(amts)
    for k in range(1, len(rs)):
        if rs[k]['amount'] <= 1_000_000 and max(amts[:k]) >= 20_000_000: F.append('token_allocation'); break
    if len(rs) > 1 and peak >= 100_000_000 and amts[-1] <= 0.1 * peak: F.append('shrunk_90pct')
    if len({r['ergp'] for r in rs}) > 1: F.append('recoded')
    if len({norm(r['title']) for r in rs}) > 1: F.append('renamed')
    seen = False
    for r in rs:
        if r['status'] == 'NEW' and seen: F.append('new_again'); break
        if r['status'] == 'ONGOING': seen = True
    for k in range(1, len(rs)):
        a0, a1 = rs[k-1]['amount'], rs[k]['amount']
        if a1 >= 3 * max(a0, 1) and a1 - a0 >= 500_000_000: F.append('cost_jump'); break
    if len(set(yrs)) > 1 and max(yrs) - min(yrs) + 1 > len(set(yrs)): F.append('gap_year')
    return F


# Source files listed under "2020" on the Budget Office site that are not 2020 budgets (checked 17 Dec 2026).
# Their records stay in records.jsonl (IDs must not shift) but are left out of every analysis and export.
EXCLUDED_FILES = {
    '2020_federal-ministry-of-water-resources.txt': 'is the 2014 Appropriation Act (FMWR codes, no ERGP codes, page footers say 2014)',
    '2020_federal-ministry-of-health.txt': 'is the 2017 budget proposal (page footers say 2017 FGN budget proposal)',
    '2020_federal-ministry-of-agriculture-and-rural-development.txt': 'is a 2022 document (2,536 of its 2,617 codes are in the 2022 budget; footers say 2022 Appropriation Amendment)',
    '2020_federal-ministry-of-education.txt': 'is a 2022 document (2,502 of its 2,518 codes are in the 2022 budget; footers say 2022 Appropriation Amendment)',
}
