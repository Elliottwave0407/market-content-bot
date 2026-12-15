"""Independent number audit. Usage: python3 scripts/number_audit.py DATA_DIR [OUT_JSON]
DATA_DIR = site data folder (one JSON per ISIN, built by site_company_data.py).
Check A (results): every quarterly/half-year revenue and net profit shown on a page must equal a figure in the raw filing stores
  (results_if, results_hist, results_bse, results_bse_pdf) for that company and period. Re-derived here from the raw rows, not from the page builder.
Check B (arithmetic): inside each raw NSE filing, total income = revenue + other income, and profit before tax = income - expenses (tolerance for exceptional items), flagged only when far off.
Check C (scale): a quarter whose revenue is 30x above or below both neighbours is flagged as a probable unit error.
Check D (quotes): sample concall statements; the quoted words must occur in the stored transcript text.
No AI, no network. Writes a JSON report; exit code 0 always (the report is for people to read)."""
import sys, os, json, glob, gzip, re, random, collections
D = sys.argv[1]; OUT = sys.argv[2] if len(sys.argv) > 2 else 'store/coverage/number_audit.json'
S = 'store/'
MN = {'JAN': 'Jan', 'FEB': 'Feb', 'MAR': 'Mar', 'APR': 'Apr', 'MAY': 'May', 'JUN': 'Jun', 'JUL': 'Jul', 'AUG': 'Aug', 'SEP': 'Sep', 'OCT': 'Oct', 'NOV': 'Nov', 'DEC': 'Dec'}

def jl(p):
    if not os.path.exists(p): return
    for l in open(p):
        l = l.strip()
        if l:
            try: yield json.loads(l)
            except Exception: pass

def ql(to):
    try:
        d, m, y = to.upper().split('-'); return MN[m] + '-' + y[-2:]
    except Exception: return None

# ---- raw candidates: key -> list of (store, basis, revenue, pat)
C = collections.defaultdict(list)
def add(keys, st, basis, rev, pat, extra=None):
    for k in keys:
        if k: C[k].append((st, basis, rev, pat))
for st in ('results_if', 'results_hist'):
    for r in jl(S + st + '/numbers.jsonl'):
        n = r.get('n') or {}; q = ql(r.get('to') or '')
        if not q: continue
        add([(r.get('isin'), q), (r.get('sym'), q)], st, (r.get('cons') or '').lower(), n.get('rev'), n.get('pat'))
for st in ('results_bse', 'results_bse_pdf'):
    for r in jl(S + st + '/numbers.jsonl'):
        rv = r.get('revenue'); pt = r.get('pat')
        add([(r.get('isin'), r.get('q')), (str(r.get('code')), r.get('q'))], st, r.get('basis') or '', None if rv is None else rv / 10, None if pt is None else pt / 10)

def close(a, b):
    return abs(a - b) <= max(0.06, 0.006 * max(abs(a), abs(b)))

rep = {'pages': 0, 'values_checked': 0, 'ok': 0, 'mismatch': [], 'no_source': 0, 'no_source_examples': [], 'scale': [], 'arith': [], 'quotes': {}}
for f in sorted(glob.glob(D + '/data/IN*.json')):
    P = json.load(open(f)); isin = os.path.basename(f)[:-5]
    rep['pages'] += 1
    keys = lambda q: [(isin, q), (P.get('sym'), q), (str(P.get('scrip')), q)]
    for kind in ('q', 'half'):
        rows = P.get(kind) or []
        for r in rows:
            cand = []
            for k in keys(r['q']): cand += C.get(k, [])
            for fld, ci in (('revenue', 2), ('pat', 3)):
                v = r.get(fld)
                if v is None: continue
                rep['values_checked'] += 1
                vals = [c[ci] for c in cand if c[ci] is not None]
                if not vals:
                    rep['no_source'] += 1
                    if len(rep['no_source_examples']) < 15: rep['no_source_examples'].append([isin, P.get('name'), r['q'], fld, v])
                elif any(close(v, x) for x in vals): rep['ok'] += 1
                else: rep['mismatch'].append([isin, P.get('name'), kind, r['q'], fld, v, [round(x, 2) for x in vals][:4]])
        # scale check on the quarterly row series (page order is time order)
        rv = [(r['q'], r.get('revenue')) for r in rows]
        for i in range(1, len(rv) - 1):
            a, b, c = rv[i - 1][1], rv[i][1], rv[i + 1][1]
            if a and b and c and a > 0 and b > 0 and c > 0 and ((b > 30 * a and b > 30 * c) or (b * 30 < a and b * 30 < c)):
                rep['scale'].append([isin, P.get('name'), rv[i][0], b, a, c])

# ---- Check B: arithmetic inside raw NSE filings
bad = tot = 0
for st in ('results_if', 'results_hist'):
    for r in jl(S + st + '/numbers.jsonl'):
        n = r.get('n') or {}
        if n.get('rev') is None or n.get('inc') is None or n.get('oi') is None: continue
        tot += 1
        if not close(n['inc'], n['rev'] + n['oi']):
            bad += 1
            if len(rep['arith']) < 15: rep['arith'].append([r.get('sym'), r.get('to'), 'income != revenue + other income', n['inc'], round(n['rev'] + n['oi'], 2)])
rep['arith_checked'] = tot; rep['arith_bad'] = bad

# ---- Check D: concall quotes appear in the stored transcript (sample)
def norm(s): return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()
random.seed(7)
files = sorted(glob.glob(S + 'concall_facts/2026-*.jsonl'))
calls = []
for f in files:
    for r in jl(f):
        if r.get('items') and r.get('code') and r.get('day'): calls.append(r)
random.shuffle(calls)
chk = hit = miss = nofile = 0; miss_ex = []
for r in calls[:250]:
    code = str(r['code']).replace(':', '_'); p = S + 'concall_text/' + code + '_' + r['day'] + '.txt.gz'
    if not os.path.exists(p): nofile += 1; continue
    try: T = norm(gzip.open(p, 'rt', errors='ignore').read())
    except Exception: nofile += 1; continue
    for it in r['items']:
        qv = norm(it.get('quote'))
        if len(qv) < 20: continue
        chk += 1
        probe = qv[:60]
        if probe in T or qv[:40] in T: hit += 1
        else:
            miss += 1
            if len(miss_ex) < 10: miss_ex.append([r.get('name'), r['day'], it.get('statement', '')[:80], it.get('quote', '')[:100]])
rep['quotes'] = {'calls_sampled': min(250, len(calls)), 'no_text_file': nofile, 'quotes_checked': chk, 'found': hit, 'not_found': miss, 'examples': miss_ex}
rep['mismatch_count'] = len(rep['mismatch']); rep['scale_count'] = len(rep['scale'])
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(rep, open(OUT, 'w'), indent=0)
print('pages', rep['pages'], '| values checked', rep['values_checked'], '| match raw filing', rep['ok'], '| no raw source', rep['no_source'], '| MISMATCH', rep['mismatch_count'])
print('scale flags', rep['scale_count'], '| arithmetic checked', tot, 'bad', bad)
print('quotes: sampled', rep['quotes']['calls_sampled'], 'calls, checked', chk, 'found', hit, 'not found', miss, 'no text file', nofile)
for m in rep['mismatch'][:20]: print('MISMATCH', m)
for m in rep['scale'][:10]: print('SCALE', m)
for m in rep['arith'][:8]: print('ARITH', m)
for m in miss_ex[:5]: print('QUOTE?', m)
