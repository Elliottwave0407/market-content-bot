"""Technical desk data: python3 scripts/site_tech_desk.py PRICES_DIR COMPANIES_JSON OUT_JSON
Facts from stored daily candles only (split/bonus adjusted, closing basis). No scores, grades or buy/sell.
Per company: closed at its highest close of the last 1 month (21 sessions), 6 months (126), 1 year (252) and in all stored history;
trend state from the 50-day and 200-day simple averages of the close; recent 50/200-day crossover; 20-day average traded value."""
import sys, json, glob, os, datetime
PR, CO, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
meta = {r[0]: r for r in json.load(open(CO))['rows']}
W = {'m1': 21, 'm6': 126, 'y1': 252}
files = sorted(glob.glob(PR + '/INE*.json'))
last_all = ''
data = {}
for f in files:
    try: p = json.load(open(f))
    except Exception: continue
    if p.get('t'): data[p['isin']] = p; last_all = max(last_all, p['t'][-1])
rows = []; skipped = {'stale': 0, 'short': 0, 'nometa': 0}
lastd = datetime.date.fromisoformat(last_all)
def sma(c, n, end=None):
    e = len(c) if end is None else end
    return sum(c[e - n:e]) / n
for isin, p in data.items():
    if isin not in meta: skipped['nometa'] += 1; continue
    t, c, v = p['t'], p['c'], p.get('v') or []
    if (lastd - datetime.date.fromisoformat(t[-1])).days > 5: skipped['stale'] += 1; continue
    n = len(c)
    if n < 60 or c[-1] is None: skipped['short'] += 1; continue
    px = c[-1]; r = {'i': isin, 's': meta[isin][1], 'n': meta[isin][2], 'sec': meta[isin][3], 'mc': meta[isin][4], 'px': round(px, 2), 'd': t[-1]}
    for k, w in W.items():
        if n >= w:
            hi = max(c[-w:]); r['h' + k] = 1 if px >= hi - 1e-9 else 0
            if k == 'y1': r['gap'] = round((px / hi - 1) * 100, 1)
        else: r['h' + k] = None
    r['hall'] = 1 if (n >= 500 and px >= max(c) - 1e-9) else (None if n < 500 else 0)
    r['from'] = t[0]
    for k, w in (('r1m', 21), ('r6m', 126), ('r1y', 252)):
        if n > w and c[-1 - w]: r[k] = round((px / c[-1 - w] - 1) * 100, 1)
    if n >= 200:
        s50, s200 = sma(c, 50), sma(c, 200); s200b = sma(c, 200, n - 20) if n >= 220 else None; s50b = sma(c, 50, n - 20)
        r['s50'] = round(s50, 2); r['s200'] = round(s200, 2)
        if s50 > s200: tr = 'up' if px > s50 else ('pb' if px > s200 else 'bd')
        else: tr = 'rc' if px > s50 else 'dn'
        r['tr'] = tr
        if s200b: r['r200'] = 1 if s200 > s200b else 0
        if s200b:
            before = s50b - s200b; now = s50 - s200
            if before <= 0 < now: r['x'] = 'g'
            elif before >= 0 > now: r['x'] = 'd'
    if len(v) >= 20 and all(x is not None for x in v[-20:]):
        r['tv'] = round(sum(c[-20 + j] * v[-20 + j] for j in range(20)) / 20 / 1e7, 2)
    rows.append(r)
json.dump({'asof': last_all, 'n': len(rows), 'rows': rows}, open(OUT, 'w'), separators=(',', ':'))
cnt = lambda k: sum(1 for r in rows if r.get(k) == 1)
print('tech desk rows', len(rows), 'asof', last_all, 'skipped', skipped, '| at 1M high', cnt('hm1'), '6M', cnt('hm6'), '1Y', cnt('hy1'), 'all', cnt('hall'), '| size KB', os.path.getsize(OUT) // 1024)
from collections import Counter
print('trend', dict(Counter(r.get('tr') for r in rows)))
