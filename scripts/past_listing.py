"""List every concall transcript and investor presentation filed from 2018-01-01 to 2024-03-31 on BSE and NSE -> store/past_listing/{bse,nse}.jsonl, then merged.jsonl (one row per company and week; k = call or deck). No AI. Resumable by window. python scripts/past_listing.py bse|nse|merge"""
import os, sys, re, json, time, tempfile, collections, datetime as dt
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ci_out import p, publish
D = "store/past_listing"; os.makedirs(D, exist_ok=True); T0 = time.time(); BUDGET = float(os.environ.get("BUDGET_MIN") or "150")
A, Z = dt.date(2018, 1, 1), dt.date(2024, 3, 31); LANE = sys.argv[1]
BAD = re.compile(r"annual general|\bagm\b|postal ballot|\begm\b|webinar|extra-?ordinary", re.I)
def wins(n):
    a = A
    while a <= Z: yield a, min(a + dt.timedelta(days=n - 1), Z); a += dt.timedelta(days=n)
def load(fn, d):
    try: return json.load(open(fn))
    except Exception: return d
if LANE == "bse":
    from bse import BSE
    done = set(load(f"{D}/_done_bse.json", [])); f = open(f"{D}/bse.jsonl", "a", encoding="utf-8")
    CATS = (("call", "Earnings Call Transcript"), ("deck", "Investor Presentation"), ("meet", "Analyst / Investor Meet"))
    def one(w):
        a, z = w; out = []
        for k, sub in CATS:
            for t in range(4):
                try:
                    rows = []; pg = 1
                    with BSE(download_folder=tempfile.mkdtemp()) as b:
                        g = b.session.get; b.session.get = lambda *x, **y: g(*x, **{**y, "timeout": 60})
                        while pg <= 60:
                            r = b.announcements(page_no=pg, from_date=dt.datetime.combine(a, dt.time()), to_date=dt.datetime.combine(z, dt.time()), category="Company Update", subcategory=sub); tb = r.get("Table") or []; rows += tb
                            if not tb or len(rows) >= ((r.get("Table1") or [{}])[0].get("ROWCNT") or 0): break
                            pg += 1
                    for x in rows:
                        s = f"{x.get('NEWSSUB') or ''} {x.get('HEADLINE') or ''} {(x.get('MORE') or '')[:400]}"
                        if not x.get("ATTACHMENTNAME") or BAD.search(s): continue
                        kk = k if k != "meet" else ("call" if re.search(r"transcript", s, re.I) else "deck" if re.search(r"presentation", s, re.I) else None)
                        if kk: out.append({"k": kk, "code": str(x.get("SCRIP_CD")), "name": x.get("SLONGNAME"), "at": (x.get("NEWS_DT") or "")[:19], "head": re.sub(r"\s+", " ", s)[:160], "url": "https://www.bseindia.com/xml-data/corpfiling/AttachHis/" + x["ATTACHMENTNAME"]})
                    break
                except Exception: time.sleep(5 * (t + 1))
            else: return w, None
        return w, out
    todo = [w for w in wins(7) if str(w[0]) not in done]; n = bad = 0
    with ThreadPoolExecutor(3) as ex:
        for i in range(0, len(todo), 12):
            if (time.time() - T0) / 60 > BUDGET: p("budget reached"); break
            for w, o in ex.map(one, todo[i:i + 12]):
                if o is None: bad += 1; continue
                for r in o: f.write(json.dumps(r, ensure_ascii=False) + "\n"); n += 1
                done.add(str(w[0]))
            f.flush(); json.dump(sorted(done), open(f"{D}/_done_bse.json", "w")); p("bse windows", len(done), "rows", n, "failed", bad, f"{(time.time() - T0) / 60:.0f} min")
elif LANE == "nse":
    import nse_results as nse
    done = set(load(f"{D}/_done_nse.json", [])); f = open(f"{D}/nse.jsonl", "a", encoding="utf-8"); n = bad = 0
    for a, z in wins(4):
        for idx in ("equities", "sme"):
            k = f"{idx}|{a}"
            if k in done: continue
            if (time.time() - T0) / 60 > BUDGET: p("budget reached"); break
            j = None
            for t in range(4):
                try:
                    r = nse.sess().get("https://www.nseindia.com/api/corporate-announcements", params={"index": idx, "from_date": a.strftime("%d-%m-%Y"), "to_date": z.strftime("%d-%m-%Y")}, headers={"Referer": nse.REF}, timeout=90)
                    if r.status_code == 200: j = r.json() if r.text.strip() else []; break
                except Exception: pass
                nse._S["sess"] = None; time.sleep(3 * (t + 1))
            if j is None: bad += 1; continue
            for x in j if isinstance(j, list) else []:
                s = f"{x.get('desc') or ''} | {x.get('attchmntText') or ''}"; u = x.get("attchmntFile") or ""
                if not u.lower().endswith(".pdf") or BAD.search(s): continue
                kk = "call" if re.search(r"transcript", s, re.I) else "deck" if re.search(r"presentation", s, re.I) else None
                if kk: f.write(json.dumps({"k": kk, "sym": x.get("symbol"), "isin": x.get("sm_isin"), "name": x.get("sm_name"), "at": x.get("an_dt"), "head": re.sub(r"\s+", " ", s)[:160], "url": u}, ensure_ascii=False) + "\n"); n += 1
            done.add(k); time.sleep(0.2)
        if a.day <= 4: f.flush(); json.dump(sorted(done), open(f"{D}/_done_nse.json", "w")); p("nse to", z, "rows", n, "failed", bad, f"{(time.time() - T0) / 60:.0f} min")
    json.dump(sorted(done), open(f"{D}/_done_nse.json", "w"))
else:
    mc = json.load(open("store/mcap/mcap.json")); c2i = {str(v.get("s")): i for i, v in mc.items() if v.get("s")}; s2i = {r["sym"]: r["isin"] for r in json.load(open("store/coverage/ledger.json"))["rows"] if r.get("sym")}
    L = []
    for src in ("bse", "nse"):
        try: rows = [json.loads(l) for l in open(f"{D}/{src}.jsonl", encoding="utf-8")]
        except FileNotFoundError: continue
        for r in rows:
            at = r["at"] or ""
            if src == "nse":
                try: at = dt.datetime.strptime(at, "%d-%b-%Y %H:%M:%S").isoformat()
                except Exception: continue
            i = c2i.get(r.get("code") or "") if src == "bse" else (s2i.get(r.get("sym")) or r.get("isin"))
            L.append({"k": r["k"], "isin": i, "key": i or (r.get("code") or r.get("sym")), "name": r.get("name"), "day": at[:10], "at": at, "src": src, "url": r["url"], "head": r["head"]})
    L.sort(key=lambda x: (x["k"], x["key"] or "", x["at"])); out = []
    for r in L:
        q = out[-1] if out else None
        if q and q["k"] == r["k"] and q["key"] == r["key"] and (dt.date.fromisoformat(r["day"]) - dt.date.fromisoformat(q["day"])).days <= 7:
            if r["url"] != q["url"]: q.setdefault("alts", []).append({"src": r["src"], "url": r["url"]})
        else: out.append(r)
    with open(f"{D}/merged.jsonl", "w", encoding="utf-8") as f:
        for r in out: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    c = collections.Counter((r["k"], r["day"][:4]) for r in out); p("merged", len(out), "listed companies", sum(bool(r["isin"]) for r in out), {f"{k} {y}": n for (k, y), n in sorted(c.items())})
publish()
