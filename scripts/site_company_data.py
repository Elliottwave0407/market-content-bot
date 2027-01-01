"""Company page data for the site: python3 scripts/site_company_data.py PAGES_DIR OUT_DIR
PAGES_DIR = output of scripts/company_pages.py (one JSON per ISIN). Writes OUT_DIR/companies.json (search list) and OUT_DIR/data/<ISIN>.json.
Facts only: no verdict tier, tags, scores or ratings are copied. Nothing is typed in by hand; every number comes from the stores.
Per company: quarterly results, coverage, price history (split-adjusted by chaining close/previous close), annual-report facts (latest year), concall statements by call,
presentation facts, exchange surveillance (ESM) flag. Machine-extracted text is trimmed, never rewritten."""
import re, sys, os, json, glob, gzip, csv, datetime, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from price_splits import factor as split_factor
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
    if isinstance(P, dict) and P.get('isin'): pages.append(P)
isins = {P['isin'] for P in pages}
# market cap for companies BSE's list does not cover: paid-up capital / face value x last close (scripts/mcap_derive.py; checked against BSE's own figure, 91% within 5%)
try:
    _MD = json.load(open(S + 'mcap/mcap_derived.json'))
    for P in pages:
        if not P.get('mcap_cr') and (_MD.get(P['isin']) or {}).get('m'): P['mcap_cr'] = _MD[P['isin']]['m']; P['mcap_est'] = True
except Exception: pass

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

# prices: chain close / our last stored close. The exchanges do NOT change the previous close on a split day (found 1 Jan 2027), so splits, bonuses and demergers are found from the opening price
px = collections.defaultdict(lambda: {'N': {}, 'B': {}})
for f in sorted(glob.glob(S + 'prices/d/*.csv.gz')):
    for r in csv.reader(gzip.open(f, 'rt')):
        if len(r) < 10 or r[2] not in isins: continue
        try: c, pc, op = float(r[8]), float(r[9]), float(r[5] or 0)
        except ValueError: continue
        if c > 0 and pc > 0 and r[0] not in px[r[2]][r[1]]: px[r[2]][r[1]][r[0]] = (c, pc, op)

def price_block(isin, fdates=()):
    ex = px[isin]; side = 'N' if len(ex['N']) >= len(ex['B']) else 'B'; D = ex[side]
    if len(D) < 30: return None
    days = sorted(D); idx = []; v = 1.0; p0 = None
    for d in days:
        c, pc, op = D[d]; p0 = p0 or pc; f = split_factor(op / p0); r = c / (p0 * f)      # from our own last close: a trading day missing in the store (1 Feb and 8 Nov 2026, both Sundays) no longer loses its move; f is 1 on a normal day
        v *= r; idx.append(v); p0 = c
    last = D[days[-1]][0]; adj = [last * x / idx[-1] for x in idx]
    def ret(n): return None if len(adj) <= n else round((adj[-1] / adj[-1 - n] - 1) * 100, 1)
    yr = adj[-252:]; hi, lo = max(yr), min(yr)
    sma = lambda n: round(sum(adj[-n:]) / n, 2) if len(adj) >= n else None
    wk = {}
    for d, p in zip(days, adj):
        y, w, _ = datetime.date.fromisoformat(d).isocalendar(); wk[(y, w)] = [d, round(p, 2)]
    m1 = None
    if days[-1] in bench and len(days) > 252 and days[-253] in bench: m1 = round((bench[days[-1]] / bench[days[-253]] - 1) * 100, 1)
    rx = []
    for fd in sorted(set(fdates), reverse=True):
        b = max([i for i, d in enumerate(days) if d < fd] or [-1])
        if b < 0 or b + 1 >= len(adj): continue
        def at(n): return round((adj[b + n] / adj[b] - 1) * 100, 1) if b + n < len(adj) else None
        rx.append({'d': fd, 'b': round(adj[b], 2), 'r1': at(1), 'r5': at(5), 'r20': at(20)})
        if len(rx) >= 4: break
    ev = [d for d in sorted(set(fdates)) if days[0] < d <= days[-1]][-8:]
    return {'first': days[0], 'n': len(days), 'rx': rx[::-1], 'ev': ev, 'ex': 'NSE' if side == 'N' else 'BSE', 'last': round(last, 2), 'date': days[-1], 'r1m': ret(21), 'r3m': ret(63), 'r6m': ret(126), 'r1y': ret(252),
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

# FY2025 annual report (previous year; read 19 Dec 2026). Read by the company pages (c.html) since 23 Dec 2026.
def ar25_block(isin):
    f = S + f'annual_report_deep_fy25/{isin}_2025.json'
    if not os.path.exists(f): return None
    try: A = json.load(open(f))
    except Exception: return None
    if A.get('skip'): return None
    F = A.get('facts') or {}
    keep = ['outlook', 'capex_plans', 'orders_or_contracts']
    out = {k: trim(F[k]) for k in keep if F.get(k)}
    if not out: return None
    out['fy'] = A.get('fy') or 2025; out['src'] = A.get('src')
    return out

# concall statements by call
CALLS = collections.defaultdict(list)
for f in sorted(glob.glob(S + 'concall_facts*/*.jsonl')):
    for r in jl(f):
        if r.get('code'): CALLS[str(r['code'])[4:] if str(r['code']).startswith('NSE:') else str(r['code'])].append(r)      # NSE-filed transcripts are keyed 'NSE:SYMBOL'; pages look them up by symbol (261 companies' calls were not shown until 10 Dec)
        if r.get('symbol') and str(r['symbol']) != str(r.get('code') or '')[4:]: CALLS[str(r['symbol'])].append(r)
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

import re as _re2
NM2I = {_re2.sub(r'[^a-z0-9]', '', str(P.get('name') or '').lower()): P['isin'] for P in pages if P.get('name')}
PPT = collections.defaultdict(dict)
for f in sorted(glob.glob(S + 'ppt_facts/*.jsonl')):
    for r in jl(f):
        i_ = r.get('isin') if r.get('isin') not in (None, 'None') else None
        if not i_: i_ = NM2I.get(_re2.sub(r'[^a-z0-9]', '', str(r.get('name') or '').lower()))      # NSE-read decks carry a name but no ISIN (956 decks were dropped until 10 Dec)
        if i_ in isins and r.get('items'): PPT[i_][r['day']] = r
def ppt_block(isin):
    out = []
    for d in sorted(PPT[isin], reverse=True)[:3]:
        r = PPT[isin][d]
        out.append({'day': d, 'url': r.get('url'), 'items': [{'cat': x.get('cat'), 'st': trim(x.get('statement') or ''), 'per': x.get('period'), 'slide': x.get('slide')} for x in (r['items'] or [])[:6]]})
    return out

try: ESM = json.load(open(S + 'esm/bse_latest.json'))['list']
except Exception: ESM = {}

# ---- ratios from stored quarterly results (trailing four quarters) ----
MQ = {'Mar': 0, 'Jun': 1, 'Sep': 2, 'Dec': 3}
def qi(l):
    m, y = l.split('-'); return (2000 + int(y)) * 4 + MQ[m]
def ssum(by, end, k):
    v = [by.get(end - j, {}).get(k) for j in range(4)]
    return None if any(x is None for x in v) else sum(v)
def metrics(P):
    by = {}
    for x in P['quarters']:
        try: by[qi(x['q'])] = x
        except Exception: pass
    if not by: return None
    e = max(by); M = {'asq': by[e]['q']}
    for k in ('revenue', 'ebitda', 'pat', 'pbt', 'fin', 'oi', 'tax', 'emp', 'dep'):
        M[k] = ssum(by, e, k); M['p_' + k] = ssum(by, e - 4, k)
    if M['revenue'] is None or M['ebitda'] is None or M['pat'] is None: return None
    mc = P.get('mcap_cr'); R = {'asq': M['asq']}
    R['pbt'] = None if M['pbt'] is None else round(M['pbt'], 1); R['fin'] = None if M['fin'] is None else round(M['fin'], 1)
    R['rev'] = round(M['revenue'], 1); R['ebitda'] = round(M['ebitda'], 1); R['pat'] = round(M['pat'], 1)
    ly = by.get(e - 4)  # same quarter a year earlier
    R['rev_g'] = round((by[e]['revenue'] / ly['revenue'] - 1) * 100, 1) if ly and ly.get('revenue') and ly['revenue'] > 0 else None
    R['pat_g'] = round((by[e]['pat'] / ly['pat'] - 1) * 100, 1) if ly and ly.get('pat') and ly['pat'] > 0 else None
    R['em'] = round(M['ebitda'] / M['revenue'] * 100, 1) if M['revenue'] > 0 else None
    R['em_prev'] = round(M['p_ebitda'] / M['p_revenue'] * 100, 1) if M['p_revenue'] and M['p_ebitda'] is not None and M['p_revenue'] > 0 else None
    R['nm'] = round(M['pat'] / M['revenue'] * 100, 1) if M['revenue'] > 0 else None
    R['pe'] = round(mc / M['pat'], 1) if mc and M['pat'] > 0 else None
    R['ps'] = round(mc / M['revenue'], 2) if mc and M['revenue'] > 0 else None
    R['cover'] = round(M['ebitda'] / M['fin'], 1) if M['fin'] and M['fin'] > 0 and M['ebitda'] is not None else None
    R['oi_share'] = round(M['oi'] / M['pbt'] * 100, 0) if M['oi'] is not None and M['pbt'] and M['pbt'] > 0 else None
    R['tax_rate'] = round(M['tax'] / M['pbt'] * 100, 0) if M['tax'] is not None and M['pbt'] and M['pbt'] > 0 else None
    R['emp_pct'] = round(M['emp'] / M['revenue'] * 100, 1) if M['emp'] is not None and M['revenue'] > 0 else None
    R['dep_pct'] = round(M['dep'] / M['revenue'] * 100, 1) if M['dep'] is not None and M['revenue'] > 0 else None
    return R
MET = {P['isin']: metrics(P) for P in pages}
PINFO = {P['isin']: P for P in pages}

# ---- peers: same machine-grouped business sub-group (taxonomy v0), only companies we hold results for ----
import math, statistics
SUB = {}
try:
    T = json.load(open(os.environ.get('TAXONOMY') or '/home/claude/fingod-company-data/taxonomy/business_groups.json'))
    for g in T['groups']:
        for sg in g.get('subgroups', []):
            ms = [m['isin'] for m in sg.get('members', [])]
            for i in ms: SUB[i] = (sg.get('name') or '', ms)
except Exception: pass
# peer metrics: from MET (four quarters) when held, else from half-year rows (last two halves = twelve months); EBITDA is optional
def _half_pm(P):
    H = sorted([h for h in (P.get('half') or []) if h.get('revenue') and h.get('pat') is not None], key=lambda h: qi(h['q']))
    if len(H) < 2: return None
    a, b = H[-1], H[-2]
    ttm_rev = a['revenue'] + b['revenue']; ttm_pat = a['pat'] + b['pat']; mc = P.get('mcap_cr')
    ly = next((h for h in H if qi(h['q']) == qi(a['q']) - 2), None)
    em = None
    if a.get('ebitda') is not None and b.get('ebitda') is not None and ttm_rev > 0: em = round((a['ebitda'] + b['ebitda']) / ttm_rev * 100, 1)
    return {'rev_g': round((a['revenue'] / ly['revenue'] - 1) * 100, 1) if ly and ly['revenue'] > 0 else None, 'em': em,
            'nm': round(ttm_pat / ttm_rev * 100, 1) if ttm_rev > 0 else None, 'pe': round(mc / ttm_pat, 1) if mc and ttm_pat > 0 else None}
PM = {}
for P in pages:
    m = MET.get(P['isin'])
    if m: PM[P['isin']] = {k: m.get(k) for k in ('rev_g', 'em', 'nm', 'pe')}
    else:
        try:
            h = _half_pm(P)
            if h: PM[P['isin']] = h
        except Exception: pass
# groups: business-group taxonomy first, then the sector-map sub-sector for everyone else
SUBSEC = collections.defaultdict(list)
for i, (sc_, ss_) in sec.items():
    if ss_ and i in isins: SUBSEC[ss_].append(i)
def peers_block(isin):
    src = 'bg'
    if isin in SUB and sum(1 for i in SUB[isin][1] if i != isin and PM.get(i)) >= 2: nm, ms = SUB[isin]
    elif isin in sec and sec[isin][1] and len(SUBSEC.get(sec[isin][1], [])) >= 3: nm, ms = sec[isin][1], SUBSEC[sec[isin][1]]; src = 'sector'
    else: return None
    if not PM.get(isin): return None
    me = PINFO[isin].get('mcap_cr') or 1
    oth = [i for i in ms if i != isin and PM.get(i)]
    if len(oth) < 2: return None
    oth.sort(key=lambda i: abs(math.log((PINFO[i].get('mcap_cr') or 1) / me)))
    row = lambda i: [i, PINFO[i].get('name'), round(PINFO[i].get('mcap_cr') or 0), PM[i]['rev_g'], PM[i]['em'], PM[i]['nm'], PM[i]['pe']]
    def med(k):
        v = [PM[i][k] for i in oth if PM[i].get(k) is not None]
        return round(statistics.median(v), 1) if len(v) >= 3 else None
    return {'group': nm, 'src': src, 'n': len(oth), 'rows': [row(i) for i in oth[:8]], 'me': [PM[isin][k] for k in ('rev_g', 'em', 'nm', 'pe')], 'med': {'rev_g': med('rev_g'), 'em': med('em'), 'nm': med('nm'), 'pe': med('pe')}}

# ---- balance sheet and cash flow: store/balance (NSE integrated filings) and store/balance_pdf (read from BSE result PDFs, balanced statements only) ----
BAL = collections.defaultdict(list)
import re as _re
_DFMT = ('%d-%b-%Y', '%d-%B-%Y', '%d.%m.%Y', '%d/%m/%Y', '%d-%m-%Y', '%B %d, %Y', '%b %d, %Y', '%B %d %Y', '%d %B %Y', '%d %b %Y', '%d %B, %Y', '%Y-%m-%d', '%d-%b-%y', '%d.%m.%y', '%d/%m/%y', '%d-%m-%y', '%d %b, %Y', '%dst %B %Y', '%d %B,%Y')
def pdate(t):      # the PDF reader returns the date as printed: parse every printed form we have seen (a failed parse silently dropped 579 companies' balance sheets until 10 Dec)
    x = re.sub(r'(?<=\d)(st|nd|rd|th)\b', '', str(t or '').strip().replace('\u00a0', ' ')); x = re.sub(r'\bSept\b\.?', 'Sep', re.sub(r'\s+', ' ', x).title()).replace("'", '').replace('.,', ',')
    for f in _DFMT:
        for cand in (x, x[:11], x[:10]):
            try: return datetime.datetime.strptime(cand, f).strftime('%Y-%m-%d')
            except Exception: pass
    import calendar      # last resort: a month and a year are enough for a balance-sheet date (period ends fall on month end); a printed impossible day such as 31.09 is clamped
    m = _re.search(r'(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\W+(?:\d{1,2}\W+)?(\d{4}|\d{2})\b', x, _re.I) or _re.search(r'\d{1,2}\W+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\W*(\d{4}|\d{2})\b', x, _re.I)
    if m:
        mo = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'].index(m.group(1).lower()) + 1; yy = int(m.group(2)); yy += 2000 if yy < 100 else 0
        return '%04d-%02d-%02d' % (yy, mo, calendar.monthrange(yy, mo)[1])
    m = _re.fullmatch(r'(\d{1,2})[./-](\d{1,2})[./-](\d{4})', x)
    if m and 1 <= int(m.group(2)) <= 12:
        yy, mo = int(m.group(3)), int(m.group(2)); return '%04d-%02d-%02d' % (yy, mo, min(int(m.group(1)), calendar.monthrange(yy, mo)[1]))
    return None
for fn in ('balance', 'balance_pdf'):
    if os.path.exists(S + fn + '/numbers.jsonl'):
        for r in jl(S + fn + '/numbers.jsonl'):
            dt = pdate(r.get('to'))
            if dt and r.get('isin') and r.get('n'): BAL[r['isin']].append((dt, 0 if str(r.get('cons', '')).lower().startswith('cons') else 1, r))
def bal_block(isin):
    rows = BAL.get(isin)
    if not rows: return None
    rows.sort(key=lambda t: (t[0], -t[1])); dt = rows[-1][0]
    cur = [t for t in rows if t[0] == dt]; cur.sort(key=lambda t: t[1]); n = cur[0][2]['n']
    prev = [t for t in rows if t[0] < dt and t[0] <= (datetime.date.fromisoformat(dt) - datetime.timedelta(days=150)).isoformat()]
    pn = None; prev_dt = None
    if prev:
        pd_ = max(t[0] for t in prev); prev_dt = pd_; pc_ = sorted([t for t in prev if t[0] == pd_], key=lambda t: t[1])[0]; pn = pc_[2]['n']
    g = lambda k: n.get(k)
    borrow = None
    if g('borrowings') is not None: borrow = g('borrowings')
    elif g('borrowings_noncurrent') is not None or g('borrowings_current') is not None: borrow = (g('borrowings_noncurrent') or 0) + (g('borrowings_current') or 0)
    cash = None if g('cash') is None else g('cash') + (g('other_bank_balances') or 0)
    R_ = MET.get(isin) or {}
    B = {'to': dt, 'basis': 'consolidated' if cur[0][1] == 0 else 'standalone', 'src': 'nse' if 'xbrl' in cur[0][2] else 'bse_pdf'}
    B['assets'] = g('assets'); B['equity'] = g('equity'); B['borrow'] = None if borrow is None else round(borrow, 1); B['cash'] = None if cash is None else round(cash, 1)
    B['net_debt'] = None if borrow is None or cash is None else round(borrow - cash, 1)
    eq = g('equity')
    B['de'] = round(borrow / eq, 2) if borrow is not None and eq and eq > 0 else None
    B['cur'] = round(g('current_assets') / g('current_liabilities'), 2) if g('current_assets') and g('current_liabilities') else None
    B['rec_days'] = round(g('trade_receivables') / R_['rev'] * 365) if g('trade_receivables') is not None and R_.get('rev') and R_['rev'] > 0 else None
    B['inv_days'] = None
    B['roe'] = round(R_['pat'] / eq * 100, 1) if R_.get('pat') is not None and eq and eq > 0 else None
    cap = None if g('assets') is None or g('current_liabilities') is None else g('assets') - g('current_liabilities')
    B['roce'] = round((R_['pbt'] + R_['fin']) / cap * 100, 1) if R_.get('pbt') is not None and R_.get('fin') is not None and cap and cap > 0 else None
    B['rec'] = g('trade_receivables'); B['inv'] = g('inventories'); B['pat_ytd'] = None
    B['cfo'] = g('cfo_ytd'); B['cfo_days'] = g('ytd_days')
    B['capex'] = g('capex_ytd'); B['pe_note'] = 'ratios use the last 4 quarters of profit over the latest balance sheet (no averaging)'
    if pn: B['prev'] = {'equity': pn.get('equity'), 'borrow': (pn.get('borrowings') if pn.get('borrowings') is not None else ((pn.get('borrowings_noncurrent') or 0) + (pn.get('borrowings_current') or 0)) if (pn.get('borrowings_noncurrent') is not None or pn.get('borrowings_current') is not None) else None), 'cash': pn.get('cash'), 'assets': pn.get('assets'), 'rec': pn.get('trade_receivables'), 'inv': pn.get('inventories'), 'to': prev_dt}
    return B

import re
TOPICS = [('order_book', 'Order book'), ('capacity', 'Capacity'), ('capex', 'Capex'), ('margin', 'Margin'), ('demand', 'Demand'), ('guidance', 'Revenue and outlook')]
FUT = re.compile(r'(FY\s?-?\s?(20)?(2[7-9]|3\d)|\b20(2[7-9]|3\d)\b|(Mar|Mar-)\s?-?2[7-9]\b|next (two|three|five) years|long.term)', re.I)
def said_block(P, isin, A, A_prev=None):
    its = []   # (day, kind, cat, statement, period, url)
    for k in {str(P.get('scrip') or ''), str(P.get('sym') or '')} - {''}:
        for r in CALLS.get(k, []):
            for x in r.get('items') or []:
                its.append((r.get('day') or '', 'call', x.get('cat'), x.get('statement') or '', x.get('period') or '', r.get('src')))
    for d, r in PPT[isin].items():
        for x in r.get('items') or []:
            its.append((d, 'presentation', x.get('cat'), x.get('statement') or '', x.get('period') or '', r.get('url')))
    fy = (A or {}).get('fy')
    for x in (A or {}).get('outlook') or []:
        its.append(('', 'annual report FY' + str(fy), 'guidance', x.get('statement') if isinstance(x, dict) else str(x), '', (A or {}).get('src')))
    for x in (A or {}).get('capex_plans') or []:
        if isinstance(x, dict) and x.get('item'): its.append(('', 'annual report FY' + str(fy), 'capex', x['item'] + (f" (₹{float(x['amount_cr']):g} cr)" if isinstance(x.get('amount_cr'), (int, float)) else '') + (f" · {x['timeline']}" if x.get('timeline') else ''), x.get('timeline') or '', (A or {}).get('src')))
    for x in (A or {}).get('orders_or_contracts') or []:
        its.append(('', 'annual report FY' + str(fy), 'order_book', x.get('statement') if isinstance(x, dict) else str(x), '', (A or {}).get('src')))
    if A_prev:   # earlier annual report (FY2025): no filing date known, so it sorts before dated items like the latest report does
        fy0 = 'annual report FY' + str(A_prev.get('fy'))
        for x in A_prev.get('outlook') or []:
            its.append(('', fy0, 'guidance', x.get('statement') if isinstance(x, dict) else str(x), '', A_prev.get('src')))
        for x in A_prev.get('capex_plans') or []:
            if isinstance(x, dict) and x.get('item'): its.append(('', fy0, 'capex', x['item'] + (f" (₹{float(x['amount_cr']):g} cr)" if isinstance(x.get('amount_cr'), (int, float)) else '') + (f" · {x['timeline']}" if x.get('timeline') else ''), x.get('timeline') or '', A_prev.get('src')))
        for x in A_prev.get('orders_or_contracts') or []:
            its.append(('', fy0, 'order_book', x.get('statement') if isinstance(x, dict) else str(x), '', A_prev.get('src')))
    its = [i for i in its if i[3] and len(str(i[3])) >= 20]
    T = []
    for cat, title in TOPICS:
        L = sorted([i for i in its if i[2] == cat], key=lambda i: (i[0], i[1] if i[1].startswith('annual report') else ''))
        if not L: continue
        pick = [L[0]] + ([L[-1]] if L[-1][0] != L[0][0] and L[-1][3][:40] != L[0][3][:40] else [])
        T.append({'t': title, 'n': len(L), 'a': [{'d': i[0] or None, 'k': i[1], 's': trim(i[3], 240), 'p': i[4] or None, 'u': i[5]} for i in pick]})
    due, seen = [], set()
    for i in sorted(its, key=lambda i: i[0], reverse=True):
        if i[1] == 'presentation' or not i[4] or not FUT.search(i[4]): continue
        k = i[3][:50]
        if k in seen: continue
        seen.add(k); due.append({'d': i[0] or None, 'k': i[1], 's': trim(i[3], 220), 'p': i[4], 'u': i[5]})
        if len(due) >= 6: break
    return {'t': T, 'due': due}

def call_links(P):
    L = {}
    for k in {str(P.get('scrip') or ''), str(P.get('sym') or '')} - {''}:
        for r in CALLS.get(k, []): L[r['day']] = r.get('src')
    return [{'day': d, 'src': L[d]} for d in sorted(L, reverse=True)[:12]]
def ppt_links(isin):
    return [{'day': d, 'url': PPT[isin][d].get('url')} for d in sorted(PPT[isin], reverse=True)[:8]]

# result filing dates by NSE symbol and BSE code
FDATE = collections.defaultdict(set)
def _d(x):
    try: return datetime.datetime.strptime(x[:11], '%d-%b-%Y').strftime('%Y-%m-%d')
    except Exception: return None
for r_ in jl(S + 'results_if/filings.jsonl'):
    d_ = _d(str(r_.get('filed') or ''))
    if d_ and r_.get('sym'): FDATE['S' + r_['sym']].add(d_)
for r_ in jl(S + 'result_events/bse_raw.jsonl'):
    if r_.get('code') and r_.get('filed'): FDATE['B' + str(r_['code'])].add(str(r_['filed'])[:10])
def fdates_for(P):
    f = set(FDATE.get('S' + str(P.get('sym') or ''), ()))
    return f if f else set(FDATE.get('B' + str(P.get('scrip') or ''), ()))

import re as _re
def ann_block(P):
    rows = []
    for fn_ in (S + 'ann_watch/%s.jsonl' % P.get('scrip'), S + 'ann_watch/nse_%s.jsonl' % P.get('sym')):
        if os.path.exists(fn_): rows += jl(fn_)
    if not rows: return None
    def day(r):
        x = str(r.get('filed') or '')
        for f in ('%Y-%m-%dT%H:%M:%S', '%Y-%m-%d', '%d-%b-%Y %H:%M:%S', '%d-%b-%Y'):
            try: return datetime.datetime.strptime(x[:len(datetime.datetime.now().strftime(f))+2].strip(), f).strftime('%Y-%m-%d')
            except Exception: pass
        return x[:10]
    def txt(r):
        t = (r.get('more') or r.get('head') or '').strip()
        t = _re.sub(r'^Announcement under Regulation 30 \(LODR\)-[^ ]*( [A-Z/][A-Za-z/ -]+? -)?\s*', '', t)
        t = _re.sub(r'^(Release / Media Release|Intimation|Outcome|Update|Disclosure)\s+(Intimation of |Intimation |Press Release )?', '', t)
        t = _re.sub(r'\s+', ' ', t)
        return (t[:1].upper() + t[1:])[:260]
    def pick(subs, n):
        out = [{'d': day(r), 't': txt(r)} for r in rows if any(k in (r.get('sub') or '') or k in (r.get('cat') or '') for k in subs)]
        out.sort(key=lambda r: r['d'], reverse=True); return out[:n]
    return {'meets': pick(('Analyst / Investor Meet', 'Analysts/Institutional'), 6), 'press': pick(('Press Release',), 6), 'mgmt': pick(('Change in Management', 'Cessation'), 6),
            'orders': pick(('Award of Order',), 6), 'deals': pick(('Acquisition', 'Joint Venture', 'Allotment of Equity', 'Credit Rating'), 6),
            'n_transcripts': sum(1 for r in rows if 'Transcript' in (r.get('sub') or '')), 'n_ppt': sum(1 for r in rows if 'Presentation' in (r.get('sub') or '')), 'n_all': len(rows)}


# ---- Latest updates: exchange announcements (market-wide store ann_all + watchlist ann_watch), newest first
UPD = collections.defaultdict(dict)
for fn_ in sorted(glob.glob(S + 'ann_all/*.jsonl')):
    for r_ in jl(fn_):
        if r_.get('code'): UPD[str(r_['code'])][r_['id']] = r_
UPD_LABEL = [('Press Release', 'Press release'), ('Analyst', 'Analyst / investor meet'), ('Investor Presentation', 'Investor presentation'), ('Earnings Call', 'Earnings call transcript'),
             ('Award of Order', 'Order'), ('Acquisition', 'Acquisition'), ('Scheme of Arrangement', 'Scheme of arrangement'), ('Joint Venture', 'Joint venture'), ('Memorandum', 'Agreement / MoU'),
             ('Credit Rating', 'Credit rating'), ('Change in Management', 'Management change'), ('Resignation', 'Management change'), ('Buy', 'Buyback'), ('Dividend', 'Dividend'),
             ('Preferential', 'Fund raising'), ('Qualified Institutional', 'Fund raising'), ('Issue of Securities', 'Fund raising'), ('Strikes', 'Operations disruption'), ('Outcome without', 'Board / company update'), ('Open Offer', 'Open offer')]
UPD_SKIP = ('Financial Results', 'Outcome of Board Meeting', 'Daily Buy Back', 'Date of payment', 'Dividend Updates')
def upd_block(P, days=150):
    rows = dict(UPD.get(str(P.get('scrip') or ''), {}))
    fn_ = S + 'ann_watch/%s.jsonl' % P.get('scrip')
    if os.path.exists(fn_):
        for r_ in jl(fn_): rows.setdefault(r_.get('id'), r_)
    lim = (datetime.date.today() - datetime.timedelta(days=days)).isoformat(); out = []
    for r_ in rows.values():
        d_ = str(r_.get('filed') or '')[:10]; sub = r_.get('sub') or ''
        if d_ < lim or any(k in sub for k in UPD_SKIP): continue
        lab = next((l for k, l in UPD_LABEL if k in sub), None)
        if not lab and (r_.get('cat') or '').strip() not in ('Company Update', 'Others'): continue
        if re.search(r'newspaper|trading window|record date|rectification|certificate', sub, re.I): continue
        t = (r_.get('more') or '').strip()
        t = re.sub(r'\s+', ' ', t)
        t = re.sub(r'^.{0,320}?(we (hereby )?wish to inform( you)?,? that|we (hereby )?inform you,? that|this is to inform( you)?,? that|hereby (inform|intimate)s?( you)?,? that)\s*', '', t, flags=re.I)
        t = re.sub(r'^(This is (further )?to .{0,60}? dated [A-Za-z]+ \d+, \d{4}\.\s*)', '', t)
        if len(t) < 25:
            t = re.sub(r'\s+', ' ', r_.get('head') or '')
            t = re.sub(r'^.*?\b\d{5,6}\b\s*-\s*', '', t); t = re.sub(r'^Announcement under Regulation 30 \(LODR\)-[^ ]+( / [^ ]+)*\s*', '', t)
        t = re.sub(r'^(Release / Media Release|Press Release( / Media Release)?)\s+', '', t)
        if not lab: lab = sub or 'Update'
        t = t[:1].upper() + t[1:]
        out.append({'d': d_, 'k': lab, 't': (t if len(t) <= 240 else t[:240].rsplit(' ', 1)[0] + ' …'), 'u': ('https://www.bseindia.com/xml-data/corpfiling/AttachLive/' + r_['att']) if r_.get('att') else None})
    out.sort(key=lambda x: x['d'], reverse=True)
    return out[:30]

def nar_block(isin):
    for base in ('store/narrative',):
        fp = f'{base}/{isin}.json'
        if os.path.exists(fp):
            try:
                n = json.load(open(fp))
                if any(n.get(k) for k in ('why', 'plant', 'positives', 'concerns', 'watch')): return {k: n.get(k) or [] for k in ('why', 'plant', 'positives', 'concerns', 'watch')}
            except Exception: pass
    return None

def nf_block(isin):
    for d_ in ('news_facts', 'news_facts_dry'):
        fn_ = S + d_ + '/%s.json' % isin
        if os.path.exists(fn_):
            try: j = json.load(open(fn_))
            except Exception: continue
            out = {}
            for f in sorted(j.get('facts') or [], key=lambda x: x.get('day') or '', reverse=True):
                t = f.get('topic') or 'other'
                if t == 'other': continue
                out.setdefault(t, [])
                if len(out[t]) < 5: out[t].append({'d': f.get('day'), 'k': f.get('kind'), 't': f.get('fact'), 'p': f.get('period')})
            return out or None
    return None

LED = {}
try:
    for r_ in json.load(open(S + 'coverage/ledger.json'))['rows']: LED[r_['isin']] = r_
except Exception: pass
idx_rows = []
for P in pages:
    isin = P['isin']
    C = P.get('completeness') or {}; A = P.get('annual_report') or {}; CL = P.get('claims') or {}
    s, ss = sec.get(isin, ('', ''))
    A_full = ar_block(isin)
    complete = int(not C.get('missing') and (C.get('concalls_read') or 0) > 0 and bool(A.get('fy')))
    if LED.get(isin): complete = int(all(v[0] == 'ok' for v in LED[isin]['d'].values()))
    d = {'isin': isin, 'sym': P.get('sym'), 'name': P.get('name'), 'scrip': P.get('scrip'), 'mcap': P.get('mcap_cr'), 'mcap_est': bool(P.get('mcap_est')), 'sector': s, 'sub': ss, 'asof': today,
         'q': [{k: x.get(k) for k in ('q', 'revenue', 'ebitda', 'pat', 'margin_pct')} for x in P['quarters']],
         'cov': {'expected': C.get('expected') or [], 'held': C.get('held') or [], 'missing': C.get('missing') or [],
                 'cc_found': C.get('concalls_found'), 'cc_read': C.get('concalls_read'), 'cc_latest': C.get('latest_concall'), 'ar_fy': C.get('annual_report_fy')},
         'claims': {'total': CL.get('total'), 'by': CL.get('by_category') or {}},
         'seg': trim(A.get('segments') or [], 10, 80), 'ark': {k: A.get(k) for k in ('promoter_holding_pct', 'promoter_pledge_pct', 'employees', 'dividend_per_share', 'order_book_cr')}, 'ratios': MET.get(isin), 'bal': bal_block(isin), 'peers': peers_block(isin), 'ar': A_full, 'price': price_block(isin, fdates_for(P)), 'said': said_block(P, isin, A_full), 'said25': (said_block(P, isin, A_full, ar25_block(isin)) if ar25_block(isin) else None), 'ann': ann_block(P), 'upd': upd_block(P), 'nf': nf_block(isin), 'narr': nar_block(isin), 'calls': call_links(P), 'ppt': ppt_links(isin),
         'esm': (ESM.get(isin) or {}).get('st'), 'half': P.get('half') or [], 'basic': bool(P.get('basic')),
         'led': (LED.get(isin) or {}).get('d'), 'listing': {'seg': (LED.get(isin) or {}).get('seg'), 'grp': (LED.get(isin) or {}).get('grp')}}
    json.dump(d, open(f"{OUT}/data/{isin}.json", 'w'), separators=(',', ':'))
    idx_rows.append([isin, P.get('sym') or '', P.get('name') or '', s, round(P.get('mcap_cr') or 0), complete, len(P['quarters'])])
idx_rows.sort(key=lambda r: -r[4])
json.dump({'asof': today, 'n': len(idx_rows), 'rows': idx_rows}, open(OUT + '/companies.json', 'w'), separators=(',', ':'))
print(len(idx_rows), 'companies,', sum(r[5] for r in idx_rows), 'complete')
