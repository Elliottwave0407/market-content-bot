"""Build per-group candle files for the sector chart page: python3 scripts/sector_candles.py OUTDIR
Reads store/sector_index; writes OUTDIR/index.json (group list, ids, last date) and OUTDIR/g<id>.json = [[YYYY-MM-DD,o,h,l,c],...] (index rebased to 100 on its first day).
close_t = close_{t-1}*(1+sc/den); open/high/low are relative to the previous close using the weighted sums of each stock's own open/high/low (high and low are outer bounds)."""
import gzip, csv, glob, json, os, sys
from collections import defaultdict
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
rows = defaultdict(list)
for f in sorted(glob.glob('store/sector_index/[0-9]*.csv.gz')):
    for r in csv.reader(gzip.open(f, 'rt')): rows[r[1]].append(r)
meta = []; last = ''
for gi, (g, L) in enumerate(sorted(rows.items())):
    L.sort(key=lambda r: r[0]); prev = 100.0; out = []
    for r in L:
        den = float(r[2])
        if den <= 0: continue
        o, h, l, c = (float(r[3 + k]) / den for k in range(4))
        pc = prev; C = pc * (1 + c); O = pc * (1 + o); H = max(pc * (1 + h), O, C); Lw = min(pc * (1 + l), O, C)
        out.append([r[0], round(O, 3), round(H, 3), round(Lw, 3), round(C, 3)]); prev = C
    if len(out) < 20: continue
    json.dump(out, open(f'{OUT}/g{gi}.json', 'w'), separators=(',', ':'))
    kind, name = g[0], g[2:]
    meta.append({'id': gi, 'k': kind, 'name': name, 'from': out[0][0], 'to': out[-1][0], 'n': len(out)}); last = max(last, out[-1][0])
json.dump({'last': last, 'groups': meta}, open(f'{OUT}/index.json', 'w'), separators=(',', ':'))
print(len(meta), last)
