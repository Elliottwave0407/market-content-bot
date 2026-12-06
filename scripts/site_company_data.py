"""Company page data for the site: python3 scripts/site_company_data.py PAGES_DIR OUT_DIR
PAGES_DIR = output of scripts/company_pages.py (one JSON per ISIN). Writes OUT_DIR/companies.json (search list) and OUT_DIR/data/<ISIN>.json.
Facts only: no verdict tier, tags, scores or ratings are copied. Nothing is typed in by hand; every number comes from the stores.
Per company: quarterly results, coverage, price history (split-adjusted by chaining close/previous close), annual-report facts (latest year), concall statements by call,
presentation facts, exchange surveillance (ESM) flag. Machine-extracted text is trimmed, never rewritten."""
import sys, os, json, glob, gzip, csv, datetime, collections
PG, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT + '/data', exist_ok=True)
S = 'store/'
now = datetime.datetime.now(datetime.timezone.utc)
today = now.strftime('%Y-%m-%d')

def jl(path):
    with open(path) as f:
        for l in f:
            l = l.strip()
            if l:
                try: yield json.loads(l)
                except Exception: pass

def trim(o, ns=8, ss=330):
    if isinstance(o, str): return o if len(o) <= ss else o[:ss].rsplit(' ', 1)[0] + '…'
    if isinstance(o, list):
        out, seen = [], set()
        for x in o:
            t = trim(x, ns, ss); k = json.dumps(t, sort_keys=True)
            if k in seen: continue
            seen.add(k); out.append(t)
            if len(out) >= ns: break
        return out
    if isinstance(o, dict): return {k: trim(v, ns, ss) for k, v in o.items()}
    return o

pages = []
for f in sorted(glob.glob(PG + '/IN*.json')):
    P = json.load(open(f))
    if isinstance(P, dict) and P.get('quarters'): pages.append(P)
isins = {P['isin'] for P in pages}

# sector names
sec = {}
try:
    for c, v in json.load(open(S + 'sector_map/sector_unified.json')).items():
        if v.get('isin'): sec[v['isin']] = (v.get('sector') or '', v.get('subsector') or '')
except Exception: pass

# market index (all stocks, market-cap weighted) from the sector index store, for relative returns
mk = collections.defaultdict(lambda: [0.0, 0.0])
for f in sorted(glob.glob(S + 'sector_index/[0-9]*.csv.gz')):
    for r in csv.reader(gzip.open(f, 'rt')):
        if r[1][0] == 'S' and float(r[2]) > 0:
            mk[r[0]][0] += float(r[2]); mk[r[0]][1] += float(r[6])
bench = {}; v = 100.0
for d in sorted(mk):
    v *= 1 + mk[d][1] / mk[d][0]; bench[d] = v

# prices: chain close / previous close (previous close is split-adjusted in the store)
px = collections.defaultdict(lambda: {'N': {}, 'B': {}})
for f in sorted(glob.glob(S + 'prices/d/*.csv.gz')):
    for r in csv.reader(gzip.open(f, 'rt')):
        if len(r) < 10 or r[2] not in isins: continue
        try: c, pc = float(r[8]), float(r[9])
        except ValueError: continue
        if c > 0 and pc > 0 and r[0] not in px[r[2]][r[1]]: px[r[2]][r[1]][r[0]] = (c, pc)

def price_block(isin):
    ex = px[isin]; side = 'N' if len(ex['N']) >= len(ex['B']) else 'B'; D = ex[side]
    if len(D) < 30: return None
    days = sorted(D); idx = []; v = 1.0
    for d in days:
        c, pc = D[d]; r = c / pc
        if r > 1.5 or r < 0.5: r = 1.0
        v *= r; idx.append(v)
    last = D[days[-1]][0]; adj = [last * x / idx[-1] for x in idx]
    def ret(n): return None if len(adj) <= n else round((adj[-1] / adj[-1 - n] - 1) * 100, 1)
    yr = adj[-252:]; hi, lo = max(yr), min(yr)
    sma = lambda n: round(sum(adj[-n:]) / n, 2) if len(adj) >= n else None
    wk = {}
    for d, p in zip(days, adj):
        y, w, _ = datetime.date.fromisoformat(d).isocalendar(); wk[(y, w)] = [d, round(p, 2)]
    m1 = None
    if days[-1] in bench and len(days) > 252 and days[-253] in bench: m1 = round((bench[days[-1]] / bench[days[-253]] - 1) * 100, 1)
    return {'ex': 'NSE' if side == 'N' else 'BSE', 'last': round(last, 2), 'date': days[-1], 'r1m': ret(21), 'r3m': ret(63), 'r6m': ret(126), 'r1y': ret(252),
            'hi': round(hi, 2), 'lo': round(lo, 2), 'sma50': sma(50), 'sma200': sma(200), 'mkt1y': m1, 'w': [wk[k] for k in sorted(wk)][-160:]}

# annual report (latest year file)
def ar_block(isin):
    fs = sorted(x for x in glob.glob(S + f'annual_report_deep/{isin}_*.json') if 'priority' not in x)
    if not fs: return None
    try: A = json.load(open(fs[-1]))
    except Exception: return None
    F = A.get('facts') or {}
    keep = ['business', 'outlook', 'capex_plans', 'orders_or_contracts', 'risks', 'borrowings', 'auditor', 'governance', 'people', 'litigation', 'contingent_liabilities', 'related_party', 'subsidiaries', 'dividend_per_share']
    out = {k: trim(F[k]) for k in keep if F.get(k)}
    out['fy'] = A.get('fy'); out['src'] = A.get('src')
    return out

# concall statements by call
CALLS = collections.defaultdict(list)
for f in sorted(glob.glob(S + 'concall_facts*/*.jsonl')):
    for r in jl(f):
        if r.get('code'): CALLS[str(r['code'])].append(r)
PREF = ['guidance', 'capex', 'order_book', 'margin', 'demand', 'capacity']
def calls_block(P):
    L = {}
    for k in {str(P.get('scrip') or ''), str(P.get('sym') or '')} - {''}:
        for r in CALLS.get(k, []): L[r['day']] = r
    out = []
    for d in sorted(L, reverse=True)[:6]:
        r = L[d]; its = sorted(r.get('items') or [], key=lambda x: PREF.index(x['cat']) if x.get('cat') in PREF else 99)[:7]
        out.append({'day': d, 'src': r.get('src'), 'items': [{'cat': x.get('cat'), 'st': trim(x.get('statement') or ''), 'per': x.get('period')} for x in its]})
    return out

PPT = collections.defaultdict(dict)
for f in sorted(glob.glob(S + 'ppt_facts/*.jsonl')):
    for r in jl(f):
        if r.get('isin') in isins and r.get('items'): PPT[r['isin']][r['day']] = r
def ppt_block(isin):
    out = []
    for d in sorted(PPT[isin], reverse=True)[:3]:
        r = PPT[isin][d]
        out.append({'day': d, 'url': r.get('url'), 'items': [{'cat': x.get('cat'), 'st': trim(x.get('statement') or ''), 'per': x.get('period'), 'slide': x.get('slide')} for x in (r['items'] or [])[:6]]})
    return out

try: ESM = json.load(open(S + 'esm/bse_latest.json'))['list']
except Exception: ESM = {}

idx_rows = []
for P in pages:
    isin = P['isin']
    C = P.get('completeness') or {}; A = P.get('annual_report') or {}; CL = P.get('claims') or {}
    s, ss = sec.get(isin, ('', ''))
    complete = int(not C.get('missing') and (C.get('concalls_read') or 0) > 0 and bool(A.get('fy')))
    d = {'isin': isin, 'sym': P.get('sym'), 'name': P.get('name'), 'scrip': P.get('scrip'), 'mcap': P.get('mcap_cr'), 'sector': s, 'sub': ss, 'asof': today,
         'q': [{k: x.get(k) for k in ('q', 'revenue', 'ebitda', 'pat', 'margin_pct')} for x in P['quarters']],
         'cov': {'expected': C.get('expected') or [], 'held': C.get('held') or [], 'missing': C.get('missing') or [],
                 'cc_found': C.get('concalls_found'), 'cc_read': C.get('concalls_read'), 'cc_latest': C.get('latest_concall'), 'ar_fy': C.get('annual_report_fy')},
         'claims': {'total': CL.get('total'), 'by': CL.get('by_category') or {}},
         'seg': trim(A.get('segments') or [], 10, 80), 'ar': ar_block(isin), 'price': price_block(isin), 'calls': calls_block(P), 'ppt': ppt_block(isin),
         'esm': (ESM.get(isin) or {}).get('st')}
    json.dump(d, open(f"{OUT}/data/{isin}.json", 'w'), separators=(',', ':'))
    idx_rows.append([isin, P.get('sym') or '', P.get('name') or '', s, round(P.get('mcap_cr') or 0), complete, len(P['quarters'])])
idx_rows.sort(key=lambda r: -r[4])
json.dump({'asof': today, 'n': len(idx_rows), 'rows': idx_rows}, open(OUT + '/companies.json', 'w'), separators=(',', ':'))
print(len(idx_rows), 'companies,', sum(r[5] for r in idx_rows), 'complete')
