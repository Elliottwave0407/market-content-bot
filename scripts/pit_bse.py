"""Insider trades reported to BSE (companies listed only on BSE are in no NSE list), from BSE's own older public page. Free, no AI. Names of persons are not kept, only the category (Promoter, Director ...).
python3 scripts/pit_bse.py 2026-12-20 2027-01-02      -> store/flows/pit_bse.jsonl (added, no doubles)      without dates: the last 10 days      Env CODE=544310 one company, SHOW=1 prints only"""
import requests, re, json, os, sys, time, html, csv, io, datetime as dt
U = "https://beta.bseindia.com/corporates/Insider_Trading_new.aspx?expandable=2"; F = "store/flows/pit_bse.jsonl"; P = "ctl00$ContentPlaceHolder1$"
S = requests.Session(); S.headers.update({"User-Agent": "FinGod-research/1.0 (personal research; github.com/Elliottwave0407)"})
tx = lambda c: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
def ask(data=None):
    for i in range(3):
        try: r = S.post(U, data=data, timeout=90) if data else S.get(U, timeout=90)
        except requests.RequestException: time.sleep(8); continue
        time.sleep(2)
        if r.status_code in (401, 403, 429): sys.exit(f"BSE refused: {r.status_code}")
        if r.ok: return r.text
    return ""
def form(t): return {m[1]: html.unescape(v[1]) if (v := re.search(r'value="([^"]*)"', m[0])) else "" for m in re.finditer(r'<input[^>]*name="([^"]+)"[^>]*>', t) if not re.search(r'type="(submit|button|image|reset|checkbox|radio)"', m[0], re.I)}
def num(c):
    m = re.search(r"-?[\d,]*\.?\d+", c or ""); return float(m[0].replace(",", "")) if m else None
def day(c):
    for f in ("%d %b %Y", "%d/%m/%Y", "%d-%b-%Y"):
        try: return dt.datetime.strptime((c or "").strip(), f).strftime("%Y-%m-%d")
        except ValueError: pass
def rows(t):
    X = list(csv.reader(io.StringIO(t))); H = [h.lower() for h in X[0]] if X else []; c = lambda *w: next(i for i, h in enumerate(H) if all(x in h for x in w)); o = []
    K = dict(code=c("security code"), name=c("security name"), cat=c("category"), sec=c("type of securities acq"), q=c("number of securities acq"), val=c("value", "of securities acq"), typ=c("transaction type"), b=c("%", "prior"), a=c("post-transaction"), mode=c("mode of"), d=c("from date"), d2=c("to date"), at=c("reported to"))
    for x in X[1:]:
        if len(x) < len(H): continue
        r = {k: x[i].strip() for k, i in K.items()}; r.update({k: num(r[k]) for k in ("q", "val", "b", "a")}); r.update({k: day(r[k]) for k in ("d", "d2", "at")}); r["name"] = r["name"].rstrip("-$ "); o.append(r)
    return o
def span(a, b, code=""):
    t = ask(); f = form(t); f.update({P + "txtDate": a.strftime("%d/%m/%Y"), P + "txtTodate": b.strftime("%d/%m/%Y"), P + "fmdate": a.strftime("%Y%m%d"), P + "eddate": b.strftime("%Y%m%d"), P + "btnSubmit": "Submit"})
    if code: f.update({P + "hf_scripcode": code, P + "SmartSearch$hdnCode": code, P + "ctl00_ContentPlaceHolder1_hdnCode": code})
    t = ask(f); g = form(t); g.update({"__EVENTTARGET": P + "lnkDownload", "__EVENTARGUMENT": ""}); c = ask(g) if "lnkDownload" in t else ""      # the page shows 25 rows; its own Download link gives all of them
    return rows(c) if c and "<html" not in c[:3000].lower() else []
def main(a):
    now = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).date(); A, B = (dt.date.fromisoformat(a[0]), dt.date.fromisoformat(a[1])) if len(a) > 1 else (now - dt.timedelta(days=10), now)
    R = []; z = B
    while z >= A: y = max(A, z - dt.timedelta(days=30)); n = span(y, z, os.environ.get("CODE") or ""); R += n; print(y, z, len(n), flush=True); z = y - dt.timedelta(days=1)
    if os.environ.get("SHOW"):
        print("rows", len(R)); [print("ROW", json.dumps(r)) for r in R[:int(os.environ.get("N") or 12)]]; return
    k = lambda r: (r["code"], r["at"], r["d"], r["q"], r["val"], r["cat"], r["b"], r["a"], r["typ"]); old = [json.loads(l) for l in open(F)] if os.path.exists(F) else []; seen = {k(r) for r in old}; new = []
    for r in R:
        if k(r) not in seen: seen.add(k(r)); new.append(r)
    os.makedirs("store/flows", exist_ok=True); open(F, "a").writelines(json.dumps(r, separators=(",", ":")) + "\n" for r in new); print("insider trades", A, B, "listed", len(R), "new", len(new), "in the file", len(old) + len(new))
    if not R and (B - A).days >= 7: sys.exit("nothing listed in a week: the page may have changed")
if __name__ == "__main__": main(sys.argv[1:])
