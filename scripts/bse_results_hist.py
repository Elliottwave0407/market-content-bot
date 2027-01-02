"""Quarterly results history for BSE (step 1): for every BSE scrip in the mcap list that is NOT already covered by NSE results (ISIN not in the NSE numbers), fetch standalone and consolidated figures for quarters Mar-24 .. Sep-26 through the same BSE endpoints the live results engine uses (results_fetcher.fetch). Resumable per code. Env: DRY, MAXN, BUDGET_MIN, WORKERS(5), ALL=1 (also dual-listed codes), QFROM(121), QTO(131). REFRESH=1 (5 Dec 2026): re-fetch only the last QBACK(2) quarters up to QTO (default = newest quarter that can have filed), ignore the done list, replace rows by (code, qcode, basis), never shrink the file; this is how new quarters get appended."""
import os, sys, json, time, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from concurrent.futures import ThreadPoolExecutor
from ci_out import p, publish
import store
import results_fetcher as rf
from bse import BSE
DRY = (os.environ.get("DRY") or "1") == "1"; MAXN = int(os.environ.get("MAXN") or "0"); BUDGET = float(os.environ.get("BUDGET_MIN") or "150"); W = int(os.environ.get("WORKERS") or "5"); ALL = os.environ.get("ALL") == "1"
REFRESH = os.environ.get("REFRESH") == "1"
def _qt_now():
    import datetime as _d
    t = _d.date.today(); n = (t.year - 2026) * 12 + t.month - 1 - 3      # whole months completed since Mar-26 (qcode 129)
    return 129 + max(0, n // 3)                                           # newest quarter that has ended
QT = int(os.environ.get("QTO") or (_qt_now() if REFRESH else "131"))
QF = int(os.environ.get("QFROM") or (QT - int(os.environ.get("QBACK") or "2") + 1 if REFRESH else "121")); T0 = time.time()
OUT = os.path.join(store.ROOT, "results_bse_dry" if DRY else (os.environ.get("OUT_NAME") or "results_bse")); os.makedirs(OUT, exist_ok=True)
DATA = os.path.join(OUT, "numbers.jsonl"); STATE = os.path.join(OUT, "_done.json")
mc = json.load(open(os.path.join(store.ROOT, "mcap", "mcap.json")))
nse_isin = set()
for d in ("results_hist", "results_if"):
    try:
        for l in open(os.path.join(store.ROOT, d, "filings.jsonl"), encoding="utf-8"):
            x = json.loads(l)
            if x.get("isin"): nse_isin.add(x["isin"])
    except Exception: pass
codes = [(v["s"], v.get("n") or "", isin) for isin, v in mc.items() if v.get("s")]
only = [c for c in codes if c[2] not in nse_isin]
p("BSE scrips in mcap", len(codes), "| ISIN in NSE results", len(codes) - len(only), "| BSE-only", len(only))
todo_all = codes if ALL else only
try: done = set() if REFRESH else set(json.load(open(STATE)))
except Exception: done = set()
todo = [c for c in todo_all if c[0] not in done]
if os.environ.get("ONLY"):      # a list of codes, or "gaps": the companies of store/coverage/small_gaps.json with a quarter missing. Listed anywhere, asked again even if done
    g = os.environ["ONLY"]; g = {x["code"] for x in json.load(open(os.path.join(store.ROOT, "coverage", "small_gaps.json"))) if x["q"]} if g == "gaps" else set(g.split(",")); todo = [c for c in codes if str(c[0]) in g]
if os.environ.get("SHARD"):      # history run in parts: "0/3"
    _s, _o = map(int, os.environ["SHARD"].split("/")); todo = [c for i, c in enumerate(todo) if i % _o == _s]; DATA = os.path.join(OUT, f"numbers_{_s}.jsonl"); STATE = os.path.join(OUT, f"_done_{_s}.json")
    try: done = set(json.load(open(STATE)))
    except Exception: done = set()
    todo = [c for c in todo if c[0] not in done]
if MAXN: todo = todo[:MAXN]
p("todo", len(todo), "dry" if DRY else "live", "quarters", QF, "to", QT)
def one(c):
    code, name, isin = c; out = []
    try:
        with BSE(download_folder=tempfile.mkdtemp()) as b:
            for q in range(QT, QF - 1, -1):
                for basis in ("consolidated", "standalone"):
                    try: m = rf.fetch(b, code, name, basis, q)
                    except Exception as e: m = None
                    if m: out.append({"code": code, "name": name, "isin": isin, "q": rf.qlabel(q), "qcode": q, "basis": basis, **{k: m.get(k) for k in ("revenue", "ebitda", "pbt", "pat", "eps", "bank")}})
        return code, out, None
    except Exception as e:
        return code, [], type(e).__name__
n = nrows = errs = 0
def merge_refresh(newrows):
    """replace rows by (code, qcode, basis); never shrink the file; atomic write"""
    cur = []
    try:
        for l in open(DATA, encoding="utf-8"): cur.append(json.loads(l))
    except Exception: pass
    before = len(cur); idx = {(r["code"], r["qcode"], r["basis"]): i for i, r in enumerate(cur)}
    for r in newrows:
        k = (r["code"], r["qcode"], r["basis"])
        if k in idx: cur[idx[k]] = r
        else: idx[k] = len(cur); cur.append(r)
    if len(cur) < before: p("REFUSED: refresh would shrink", before, "->", len(cur)); return
    tmp = DATA + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        for r in cur: fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, DATA)
with ThreadPoolExecutor(W) as ex:
    for i in range(0, len(todo), 40):
        if (time.time() - T0) / 60 > BUDGET: break
        batch = []
        for code, out, err in ex.map(one, todo[i:i + 40]):
            if err: errs += 1; continue
            batch += out; done.add(code); n += 1; nrows += len(out)
        if REFRESH: merge_refresh(batch)
        else:
            with open(DATA, "a", encoding="utf-8") as fh:
                for r in batch: fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        json.dump(sorted(done), open(STATE, "w"))
        p("progress", n, "codes", nrows, "rows", errs, "errors", f"{(time.time()-T0)/60:.0f} min")
json.dump(sorted(done), open(STATE, "w"))
p("end: codes", n, "rows", nrows, "errors", errs, "| done total", len(done), "of", len(todo_all))
publish()
