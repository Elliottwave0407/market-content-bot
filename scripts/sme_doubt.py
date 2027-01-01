"""Which half-years read from an SME result PDF look like the wrong column (1 Jan 2027). One filing prints the half, the half before, the same half last year AND two full years; about 5% of the older columns were a full year or swapped.
doubts(rows, other) takes the rows of ONE filing (same company, same basis) and returns {quarter label: reason}. A doubtful row is kept with the reason but never used, and its half stays open, so the robot reads the filing of that half itself, where it is the first column.
other = {(isin, year, month): [(consolidated?, revenue in crore)]} from the exchange's own data files."""
import re, json, gzip, glob, collections
QM = {"Mar": 3, "Jun": 6, "Sep": 9, "Dec": 12}; MO = {m: k + 1 for k, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
def key(q):
    m = re.match(r"([A-Z][a-z]{2})-(\d\d)$", str(q or "").strip()); return (2000 + int(m[2]), QM[m[1]]) if m and m[1] in QM else None
def doubts(rows, other=None):
    v = {key(r["q"]): r for r in rows if key(r["q"]) and (r.get("revenue") or 0) > 0}; D = {}
    if not v: return D
    cur = next((k for k in v if v[k].get("current")), max(v)); p = (cur[0], 3) if cur[1] == 9 else (cur[0] - 1, 9); y = (cur[0] - 1, cur[1])
    for s, t in ((cur, y), (cur, p), (p, y)):
        if s in v and t in v and v[s]["revenue"] == v[t]["revenue"] and v[s].get("pat") == v[t].get("pat"): D[t] = "same figures as another half"
    a, b, d = (v[z]["revenue"] if z in v else None for z in (cur, p, y))
    if a and b and d:
        if abs(d - (a + b)) < .015 * d: D[y] = "equals two halves together, so a full year"
        elif d > 1.6 * b and d > 1.15 * a: D[y] = "looks like a full year"
        if b > 1.6 * a and b > 1.6 * d: D[p] = "looks like a full year"
    wrong = False
    for k, r in v.items():
        o = [x[1] for x in (other or {}).get((r["isin"], *k), []) if x[0] == (r.get("basis") == "consolidated")]
        if not o: continue
        g = min(abs(r["revenue"] / 10 / x - 1) for x in o)
        if g > .25: D[k] = "differs from the exchange's own figure"; wrong = wrong or k != cur
        elif g < .03: D.pop(k, None)      # confirmed
    if wrong:      # one wrong column: the other older columns of this filing are not trusted either
        for k, r in v.items():
            if k != cur and k not in D and not [1 for x in (other or {}).get((r["isin"], *k), []) if abs(r["revenue"] / 10 / x[1] - 1) < .03]: D[k] = "another column of this filing is wrong"
    return {v[k]["q"]: w for k, w in D.items()}
def exchange(R, by_sym):
    O = collections.defaultdict(list)
    for l in open(R + "results_if/numbers.jsonl"):
        r = json.loads(l); n = r.get("n") or {}
        if (n.get("rev") or 0) > 0 and 170 <= (n.get("ctx_days") or 0) <= 190:
            d, m, y = r["to"].split("-"); O[(r["isin"], int(y), MO[m.upper()])].append((str(r.get("cons"))[:1] == "C", n["rev"]))
    for f in glob.glob(R + "results_full/smeB*.gz"):
        for l in gzip.open(f, "rt"):
            r = json.loads(l); v = r.get("n") or {}
            if (v.get("rev") or 0) > 0: O[(by_sym.get(r["sym"]) or r.get("isin"), int(r["to"][:4]), int(r["to"][5:7]))].append((bool(r.get("cons")), v["rev"]))
    return O
def mark(rows, other):      # a whole store: adds "doubt" to the rows concerned, returns how many
    G = collections.defaultdict(list)
    for r in rows: r.pop("doubt", None); G[(r["isin"], r["basis"], r.get("read_from") or r.get("filed"))].append(r)
    for g in G.values():
        for q, w in doubts(g, other).items():
            for r in g:
                if r["q"] == q: r["doubt"] = w
    return sum("doubt" in r for r in rows)
