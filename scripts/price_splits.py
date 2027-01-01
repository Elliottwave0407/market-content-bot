"""Brings older prices to today's share size in a COPY of the price folder (1 Jan 2027). usage: price_splits.py DIR
Most splits and bonuses are already adjusted by the price source; some are not, and demergers never are (Bhagyanagar India, 8 Oct 2026: the copper business left, price 454 to 39).
Rule: an opening under 78% of the last close cannot happen in normal trading (exchange limits), so it is a company action. Usual ratio within 7% (rare ratio within 2.5%) = split or bonus, anything else = other action (demerger and the like). Earlier prices are multiplied, volumes divided.
Left alone: gaps of more than 15 days without trading, and stocks with hardly any trading before the day. Every change is written into the file as "adj": [[date, factor, kind]] so the page can say so."""
import json, glob, os, sys, collections, datetime as dt
CL = [1/2, 1/3, 2/3, 3/4, 1/4, 1/5, 2/5, 3/5, 1/6, 1/7, 1/8, 1/10, 1/11, 1/15, 1/20, 1/50, 1/100]; USUAL = {1/2, 1/3, 2/3, 1/4, 1/5, 1/10}; D = dt.date.fromisoformat
def factor(r):
    """r = today's open / last close. 1 on a normal day, else the factor for all earlier prices."""
    if not r or r != r or r >= .78 or r <= 0: return 1.0
    q = min(CL, key=lambda z: abs(r / z - 1)); return q if abs(r / q - 1) < (.07 if q in USUAL else .025) else r
def adjust(j):
    o, c, t, v = j["o"], j["c"], j["t"], j["v"]; A = []
    for a in range(1, len(c)):
        if not c[a - 1] or not o[a] or o[a] / c[a - 1] >= .78: continue
        r = o[a] / c[a - 1]; w = [c[k] * (v[k] or 0) for k in range(max(0, a - 10), a)]
        if (D(t[a]) - D(t[a - 1])).days > 15 or sum(w) / len(w) < 1e5: continue
        q = min(CL, key=lambda z: abs(r / z - 1)); kind = "split"
        if abs(r / q - 1) >= (.07 if q in USUAL else .025): q, kind = r, "other"      # Bhagyanagar 0.086 and Veranda 0.134 are demergers, not 10:1 or 6:1 bonuses
        for x in "ohlc": j[x][:a] = [None if z is None else round(z * q, 2) for z in j[x][:a]]
        j["v"][:a] = [int((z or 0) / q) for z in j["v"][:a]]; A.append([t[a], round(q, 4), kind])
    if A: j["adj"] = A
    return A
if __name__ == "__main__":
    n = collections.Counter(); S = []
    for f in glob.glob(os.path.join(sys.argv[1], "*.json")):
        i = os.path.basename(f)[:-5]
        if i[7:9] != "01" or i == "index": continue
        try: j = json.load(open(f)); A = adjust(j)
        except Exception as e: n["error " + type(e).__name__] += 1; continue
        if A: json.dump(j, open(f, "w"), separators=(",", ":")); [n.update([k]) for _, _, k in A]; S += [(d, i, q, k) for d, q, k in A]
        n["files"] += 1
    print("price copy adjusted:", dict(n), "latest:", sorted(S, reverse=True)[:8])
