"""Insider trades reported to BSE (companies listed only on BSE are in no NSE list), from BSE's own older public page. Free, no AI. Names of persons are not kept, only the category (Promoter, Director ...).
python3 scripts/pit_bse.py 2026-12-20 2027-01-02      -> store/flows/pit_bse.jsonl (added, no doubles)      without dates: the last 10 days      Env CODE=544310 one company, SHOW=1 prints only"""
import requests, re, json, os, sys, time, html, datetime as dt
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
pct = lambda c: float(m[1]) if (m := re.search(r"\(\s*([\d.]+)\s*\)", c or "")) else None
day = lambda c: [f"{m[2]}-{m[1]}-{m[0]}" for m in re.findall(r"(\d{2})/(\d{2})/(\d{4})", c or "")]
def rows(t):
    o = []
    for x in re.findall(r"(?s)<tr[^>]*>((?:(?!<tr\b).)*?)</tr>", t):
        c = [tx(y) for y in re.findall(r"(?s)<t[dh][^>]*>((?:(?!<t[dh]\b).)*?)</t[dh]>", x)]
        if len(c) < 15 or not re.fullmatch(r"\d{6}", c[0]): continue
        d = day(c[10]); at = day(c[-1]); o.append(dict(code=c[0], name=c[1].rstrip("-$ "), cat=c[3], b=pct(c[4]), a=pct(c[9]), sec=c[5], q=num(c[6]), val=num(c[7]), typ=c[8], mode=c[11], d=d[0] if d else None, d2=d[-1] if d else None, at=at[0] if at else None))
    return o
def span(a, b, code=""):
    t = ask(); f = form(t); f.update({P + "txtDate": a.strftime("%d/%m/%Y"), P + "txtTodate": b.strftime("%d/%m/%Y"), P + "fmdate": a.strftime("%Y%m%d"), P + "eddate": b.strftime("%Y%m%d"), P + "btnSubmit": "Submit"})
    if code: f.update({P + "hf_scripcode": code, P + "SmartSearch$hdnCode": code, P + "ctl00_ContentPlaceHolder1_hdnCode": code})
    R = []; t = ask(f); pg = 1
    while t:
        n = rows(t); R += n
        if os.environ.get("SHOW"): print("page", pg, "rows", len(n), "dates", min([r["at"] or "9" for r in n] or ["-"]), max([r["at"] or "0" for r in n] or ["-"]), "pager", sorted(set(re.findall(r"__doPostBack\((?:&#39;|')([^&']*)(?:&#39;|'),\s*(?:&#39;|')([^&']*)", t)))[:14], [tx(x)[:60] for x in re.findall(r"(?is)<(?:a|input|span)[^>]*(?:next|page|last)[^>]*>.{0,40}", t)][:8], re.findall(r'(?i)<input[^>]*type="(?:submit|image|button)"[^>]*>', t)[:6], flush=True)
        nx = re.search(r"__doPostBack\((?:&#39;|')([^&']*)(?:&#39;|'),\s*(?:&#39;|')(Page\$%d)(?:&#39;|')" % (pg + 1), t)
        if not nx or pg > 60: break
        g = form(t); g.update({"__EVENTTARGET": nx[1], "__EVENTARGUMENT": nx[2]}); t = ask(g); pg += 1
    return R
def main(a):
    now = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).date(); A, B = (dt.date.fromisoformat(a[0]), dt.date.fromisoformat(a[1])) if len(a) > 1 else (now - dt.timedelta(days=10), now); R = span(A, B, os.environ.get("CODE") or "")
    if os.environ.get("SHOW"):
        print("rows", len(R)); [print("ROW", json.dumps(r)) for r in R[:int(os.environ.get("N") or 12)]]; return
    k = lambda r: (r["code"], r["at"], r["d"], r["q"], r["val"], r["cat"], r["b"], r["a"], r["typ"]); old = [json.loads(l) for l in open(F)] if os.path.exists(F) else []; seen = {k(r) for r in old}; new = []
    for r in R:
        if k(r) not in seen: seen.add(k(r)); new.append(r)
    os.makedirs("store/flows", exist_ok=True); open(F, "a").writelines(json.dumps(r, separators=(",", ":")) + "\n" for r in new); print("insider trades", A, B, "listed", len(R), "new", len(new), "in the file", len(old) + len(new))
    if not R and (B - A).days >= 7: sys.exit("nothing listed in a week: the page may have changed")
if __name__ == "__main__": main(sys.argv[1:])
