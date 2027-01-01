"""Sector heat data from the stored daily prices: python3 scripts/sector_heat_data.py OUT.json
Per sector and sub-sector: market-cap-weighted 1D/1W/1M change, up/down counts, traded value vs 20-day average; plus top-10 gainers and losers per sector (mcap >= MINCAP crore).
Prices: store/prices/d (NSE first, BSE fallback, per ISIN, previous close corrected on split, bonus and demerger days). Sectors: store/sector_map/sector_unified.json. Mcap: store/mcap/mcap.json."""
import gzip, csv, glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from price_splits import factor
from collections import defaultdict
OUT = sys.argv[1]; MINCAP = float(os.environ.get("MINCAP", "100"))
dates = sorted({os.path.basename(f)[:10] for f in glob.glob('store/prices/d/*_N.csv.gz')})[-23:]
ret = defaultdict(dict); val = defaultdict(dict)
for d in dates:
    for s in ('N', 'B'):
        f = f'store/prices/d/{d}_{s}.csv.gz'
        if not os.path.exists(f): continue
        for r in csv.reader(gzip.open(f, 'rt')):
            try: isin = r[2]; c = float(r[8]); pc = float(r[9]); v = float(r[10])
            except Exception: continue
            if not isin.startswith('INE') or pc <= 0 or c <= 0: continue
            if isin in ret and d in ret[isin]: continue
            try: pc *= factor(float(r[5]) / pc)      # split, bonus or demerger day
            except Exception: pass
            ret[isin][d] = c / pc - 1; val[isin][d] = c * v
u = json.load(open('store/sector_map/sector_unified.json')); m = json.load(open('store/mcap/mcap.json'))
meta = {v['isin']: v for v in u.values() if v['isin'] and v['sector']}
def chain(i, ds):
    p = 1
    for d in ds:
        if d not in ret[i]: return None
        p *= 1 + ret[i][d]
    return p - 1
last = dates[-1]; W = {'1D': dates[-1:], '1W': dates[-5:], '1M': dates[-21:]}
def mk(): return {**{w: {'mc': 0, 'wr': 0, 'n': 0, 'up': 0, 'dn': 0} for w in W}, 'tv': 0, 'tv20': 0}
agg = defaultdict(mk); movers = defaultdict(list)
for i, mt in meta.items():
    if i not in ret or last not in ret[i]: continue
    mc = (m.get(i) or {}).get('m') or 0
    if mc <= 0: continue
    rs = {k: chain(i, ds) for k, ds in W.items()}
    for key in (('S', mt['sector']), ('U', mt['sector'] + '|' + (mt['subsector'] or 'Other'))):
        A = agg[key]
        for k, r in rs.items():
            if r is None or abs(r) > 1.0: continue
            a = A[k]; a['mc'] += mc; a['wr'] += mc * r; a['n'] += 1
            if r > 0.0005: a['up'] += 1
            elif r < -0.0005: a['dn'] += 1
        A['tv'] += val[i].get(last, 0) / 1e7
        A['tv20'] += sum(val[i].get(d, 0) for d in dates[-21:-1]) / 20 / 1e7
    if mc >= MINCAP and all(rs[k] is not None for k in W) and all(abs(rs[k]) <= 1.0 for k in W):
        movers[mt['sector']].append({'n': mt['name'], 's': mt['symbol'], 'mc': round(mc), **{k: round(rs[k] * 100, 2) for k in W}})
out = {'asof': last, 'sectors': [], 'subs': [], 'movers': {}}
for (t, k), v in agg.items():
    row = {'name': k, 'mcap': round(v['1D']['mc']), 'n': v['1D']['n'], 'up': v['1D']['up'], 'dn': v['1D']['dn'], 'tv': round(v['tv']), 'tv20': round(v['tv20'])}
    for w in W: row[w] = round(v[w]['wr'] / v[w]['mc'] * 100, 2) if v[w]['mc'] else None
    (out['sectors'] if t == 'S' else out['subs']).append(row)
out['subs'] = [r for r in out['subs'] if r['n'] >= 5]
for sec, L in movers.items():
    out['movers'][sec] = {w: {'up': sorted(L, key=lambda x: -x[w])[:10], 'dn': sorted(L, key=lambda x: x[w])[:10]} for w in W}
json.dump(out, open(OUT, 'w'), separators=(',', ':'))
print(last, len(out['sectors']), len(out['subs']), 'movers sectors', len(out['movers']))
