"""Own sector and sub-sector index series from stored daily prices: python3 scripts/sector_index_series.py OUT.json
Each day: market-cap-weighted (current mcap) average of constituent daily returns (adjusted previous close), chained and rebased to 100 on the first stored day.
Only stocks with a mapped sector, mcap >= MINCAP crore; days with |return| > 50% for a stock are ignored (bad ticks). Sub-sectors need >= 5 constituents."""
import gzip, csv, glob, json, os, sys
from collections import defaultdict
OUT = sys.argv[1]; MINCAP = float(os.environ.get("MINCAP", "50"))
dates = sorted({os.path.basename(f)[:10] for f in glob.glob('store/prices/d/*_N.csv.gz')})
u = json.load(open('store/sector_map/sector_unified.json')); m = json.load(open('store/mcap/mcap.json'))
meta = {v['isin']: v for v in u.values() if v['isin'] and v['sector'] and ((m.get(v['isin']) or {}).get('m') or 0) >= MINCAP}
grp = defaultdict(set)
for i, v in meta.items():
    grp['S|' + v['sector']].add(i); grp['U|' + v['sector'] + '|' + (v['subsector'] or 'Other')].add(i)
grp = {k: s for k, s in grp.items() if k[0] == 'S' or len(s) >= 5}
which = defaultdict(list)
for k, s in grp.items():
    for i in s: which[i].append(k)
series = {k: [] for k in grp}; ds = []
for d in dates:
    num = defaultdict(float); den = defaultdict(float); seen = set()
    for s in ('N', 'B'):
        f = f'store/prices/d/{d}_{s}.csv.gz'
        if not os.path.exists(f): continue
        for r in csv.reader(gzip.open(f, 'rt')):
            try: isin = r[2]; c = float(r[8]); pc = float(r[9])
            except Exception: continue
            if isin not in meta or isin in seen or pc <= 0 or c <= 0: continue
            seen.add(isin); x = c / pc - 1
            if abs(x) > 0.5: continue
            w = m[isin]['m']
            for k in which[isin]: num[k] += w * x; den[k] += w
    if not den: continue
    ds.append(d)
    for k in grp:
        prev = series[k][-1] if series[k] else 100.0
        series[k].append(round(prev * (1 + (num[k] / den[k] if den[k] else 0)), 3))
out = {'dates': ds, 'sectors': {k[2:]: v for k, v in series.items() if k[0] == 'S'}, 'subs': {k[2:]: v for k, v in series.items() if k[0] == 'U'}}
json.dump(out, open(OUT, 'w'), separators=(',', ':'))
print(len(ds), ds[0], ds[-1], len(out['sectors']), len(out['subs']))
