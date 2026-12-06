"""Sector rotation data: python3 scripts/sector_rotation.py OUT.json
Reads store/sector_index (daily per-group weighted sums) and writes, for every sector and sub-sector, a weekly trail of two numbers measured against the whole market (all stocks, market-cap weighted, built from the same store):
  x = relative trend    = 100 * RS / average(RS over the last 26 weeks), where RS = group index / market index
  y = relative momentum = 100 * x / x four weeks earlier
Both are centred on 100. Quadrants (descriptive only): x>100,y>100 Leading; x>100,y<100 Weakening; x<100,y<100 Lagging; x<100,y>100 Improving.
Also writes the 1-month and 3-month return of each group minus the market. No grades, no advice."""
import gzip, csv, glob, json, sys, datetime
from collections import defaultdict

OUT = sys.argv[1]
TRAIL = 8; AVGW = 26; MOMW = 4

rows = defaultdict(dict)  # group -> date -> (den, sc)
for f in sorted(glob.glob('store/sector_index/[0-9]*.csv.gz')):
    for r in csv.reader(gzip.open(f, 'rt')):
        den = float(r[2])
        if den > 0:
            rows[r[1]][r[0]] = (den, float(r[6]))

# market index: all sectors together, market-cap weighted daily return, chained
mk = defaultdict(lambda: [0.0, 0.0])
for g, d in rows.items():
    if g[0] != 'S':
        continue
    for dt, (den, sc) in d.items():
        mk[dt][0] += den; mk[dt][1] += sc
dates = sorted(mk)
bench = {}; v = 100.0
for dt in dates:
    v *= 1 + mk[dt][1] / mk[dt][0]; bench[dt] = v


def weekly(series):
    """last value of each ISO week -> list of (date, value) sorted"""
    w = {}
    for dt in sorted(series):
        y, wk, _ = datetime.date.fromisoformat(dt).isocalendar()
        w[(y, wk)] = (dt, series[dt])
    return [w[k] for k in sorted(w)]


def chain(d):
    out = {}; v = 100.0
    for dt in sorted(d):
        den, sc = d[dt]; v *= 1 + sc / den; out[dt] = v
    return out


wb = dict(weekly(bench))
res = []
for g, d in sorted(rows.items()):
    ser = chain(d)
    wk = [(dt, val) for dt, val in weekly(ser) if dt in wb]
    if len(wk) < AVGW + MOMW + TRAIL:
        continue
    rs = [val / wb[dt] for dt, val in wk]
    x = []
    for i in range(AVGW - 1, len(rs)):
        x.append(100 * rs[i] / (sum(rs[i - AVGW + 1:i + 1]) / AVGW))
    y = [100 * x[i] / x[i - MOMW] for i in range(MOMW, len(x))]
    xs = x[MOMW:]
    tr = [[round(xs[i], 2), round(y[i], 2)] for i in range(len(y) - TRAIL, len(y))]
    # returns vs market over about 1 and 3 months (4 and 13 weeks)
    def rel(n):
        a = wk[-1][1] / wk[-1 - n][1]; b = wb[wk[-1][0]] / wb[wk[-1 - n][0]]
        return round((a / b - 1) * 100, 2)
    res.append({'k': g[0], 'name': g[2:], 't': tr, 'r1': rel(4), 'r3': rel(13)})

asof = max(wb)
json.dump({'asof': asof, 'weeks': TRAIL, 'groups': res}, open(OUT, 'w'), separators=(',', ':'))
print(len(res), 'groups, weekly data to', asof)
