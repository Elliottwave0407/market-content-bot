"""One BSE reader for every robot (3 Jan 2027). Same name and same answers as the public 'bse' library, which it uses underneath.
Since 2 Jan 2027 09:34 BSE's data address (api.bseindia.com) refuses data-centre machines. Order: the data address first; when it says 403 it is left alone for 30 minutes and the answer comes from what BSE offers to everybody:
  filing list            public announcement feed (today) + our saved copy of it (earlier days since 2 Jan 2027, store/bse_feed)
  result figures         BSE's older result page, one quarter at a time
  list of companies      the daily price file (code, ISIN, group, price) + our last market values moved with the price
  price of a stock       the daily price file
Anything else stays refused. We never pretend to be someone else towards these pages, and nothing is sent around a refusal.
Filings are known by 'F-'+document from 3 Jan 2027 on, on both ways, so a filing is never taken twice when the data address answers again.
BSE_NEW=0 switches the new ways off; robots named in HOLD wait for the dry run unless BSE_NEW=1."""
import os as _os, sys as _sys
_here = _os.path.dirname(_os.path.abspath(__file__)); _real = next((_os.path.join(p, "bse") for p in _sys.path if p and _os.path.abspath(_os.path.join(p, "bse")) != _here and _os.path.exists(_os.path.join(p, "bse", "BSE.py"))), None)
if not _real: raise ImportError("the bse library is not installed")
__path__ = [_real, _here]
from .BSE import BSE as _BSE, SymbolParser
from .constants import *
import re, json, time, html, glob, csv, io, datetime as _dt, requests as _rq
from . import kind as _kind
from urllib.parse import parse_qsl as _qsl
HOLD = {"results-poll", "recap-daily", "content-desk"}      # these post: first the dry run
ON = _os.environ.get("BSE_NEW") != "0" and (_os.environ.get("BSE_NEW") == "1" or _os.environ.get("GITHUB_WORKFLOW") not in HOLD)
UA = {"User-Agent": "FinGod-research/1.0 (personal research; github.com/Elliottwave0407)"}
OLD = "https://beta.bseindia.com/"; WWW = "https://www.bseindia.com/"; RAW = "https://raw.githubusercontent.com/Elliottwave0407/market-content-bot/main/"
REF = {"t": 0., "n": 0}; _S = _rq.Session(); _S.headers.update(UA); _C = {}
CUT = "2027-01-03"      # from this day on a filing is named after its document
ist = lambda: _dt.datetime.now(_dt.timezone.utc).replace(tzinfo=None) + _dt.timedelta(hours=5, minutes=30)
_tx = lambda c: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
def refused(): return time.time() - REF["t"] < 1800
class _Ans:
    """an answer in the shape requests gives"""
    def __init__(s, j, code=200): s._j = j; s.status_code = code; s.ok = code < 400; s.reason = "OK" if s.ok else "Forbidden"; s.text = json.dumps(j); s.content = s.text.encode(); s.headers = {}; s.url = ""
    def json(s): return s._j
    def raise_for_status(s):
        if not s.ok: raise _rq.HTTPError(f"{s.status_code}: {s.reason}")
def _root():
    for d in (".", _os.path.join(_here, "..", "..")):
        if _os.path.isdir(_os.path.join(d, "store")): return d
    return "."
def _saved(path):
    f = _os.path.join(_root(), path); t = open(f, encoding="utf-8").read() if _os.path.exists(f) else ""
    try:
        r = _S.get(RAW + path, timeout=30); t += "\n" + r.text if r.ok else ""
    except _rq.RequestException: pass
    return t
# ---- filings
def _feed():
    """Today's filings. The feed is empty now and then, for up to five minutes, while BSE writes it: then what we already have of today is used."""
    import bse_feed as bf
    c = _C.get("feed"); t = ist().date().isoformat()
    if c and time.time() - c[0] < 20: return c[1]
    have = {(r["code"], r["att"], r["at"]): r for r in (c[1] if c else []) if r["at"][:10] == t}; R = bf.items(tries=1 if have else 3, wait=8)
    if not R and not have: have = {(r["code"], r["att"], r["at"]): r for r in map(json.loads, filter(str.strip, _saved(f"store/bse_feed/{t}.jsonl").splitlines()))}; R = [] if have else bf.items(tries=10, wait=15)
    have.update({(r["code"], r["att"], r["at"]): r for r in R}); o = sorted(have.values(), key=lambda r: r["at"])
    if not o and ist().hour >= 1: raise ConnectionError("403: Forbidden (and the public feed is empty)")
    _C["feed"] = (time.time(), o); return o
def _day(d):
    """Filings of one day: {code, name, att, at, text}"""
    if d == ist().date(): R = list(_feed())
    else:
        k = ("day", d)
        if k not in _C: _C[k] = [json.loads(l) for l in _saved(f"store/bse_feed/{d}.jsonl").splitlines() if l.strip()]
        R = _C[k]
    s = set(); o = []
    for r in R:
        k = (r["code"], r["att"] or r["text"][:80], r["at"][:16])
        if k not in s: s.add(k); o.append(r)
    return o
def _doc_kind(att):
    """The words say nothing: read the heading of the document itself (first page). Kept in store/bse_feed/doc_kind_*.jsonl"""
    D = _C.get("doc")
    if D is None:
        D = _C["doc"] = {}
        for f in glob.glob(_os.path.join(_root(), "store/bse_feed/doc_kind_*.jsonl")):
            for l in open(f):
                try: r = json.loads(l); D[r["att"]] = r
                except ValueError: pass
    if att in D: return D[att]
    if not att.lower().endswith(".pdf") or _C.get("docs", 0) >= int(_os.environ.get("BSE_DOCS") or 40): return None
    _C["docs"] = _C.get("docs", 0) + 1; r = dict(att=att, c="", s="", h="")
    try:
        b = _S.get(f"{WWW}xml-data/corpfiling/AttachLive/{att}", timeout=40).content
        if b[:4] != b"%PDF": return None
        import fitz; d = fitz.open(stream=b, filetype="pdf"); t = re.sub(r"\s+", " ", " ".join(d[i].get_text() for i in range(min(2, len(d)))))[:6000]
        m = re.search(r"\b(?:sub(?:ject)?|re|ref)\b\s*[:.\-–]+\s*(.{15,260}?)(?= dear | sir|respected|\bpursuant to|\bwith reference|\bin terms|\bwe (?:wish|hereby)|\bthis is)", t, re.I); h = m[1].strip() if m else ""
        r["h"] = h[:240]; r["c"], r["s"] = _kind.kind(h) if h else ("", "")
        if not r["s"] or r["s"] == "General":
            c, s = _kind.kind(t[300:2300]); r["c"], r["s"] = (c, s) if s else (r["c"], r["s"])
    except Exception: pass
    D[att] = r; f = _os.path.join(_root(), f"store/bse_feed/doc_kind_{re.sub(r'[^a-z-]', '', (_os.environ.get('GITHUB_WORKFLOW') or 'local').lower())}.jsonl"); _os.makedirs(_os.path.dirname(f), exist_ok=True); open(f, "a").write(json.dumps(r, ensure_ascii=False) + "\n"); return r
def nid(att, old): return "F-" + att.rsplit(".", 1)[0] if att else old
def _row(r, deep=True):
    c, s = _kind.kind(r["text"]); h = ""
    if (not s or s == "General") and deep and r["code"][:1] == "5":
        d = _doc_kind(r["att"]); c, s, h = (d["c"], d["s"], d["h"]) if d and d["s"] else (c, s, "")
    at = r["at"] + (".0" if "." not in r["at"] else ""); sub = f"{r['name']} - {r['code']} - {h or _kind.subject(c, s, r['text'])}"
    return dict(NEWSID=nid(r["att"], "F-" + r["code"] + r["at"]), SCRIP_CD=int(r["code"]) if r["code"].isdigit() else r["code"], SLONGNAME=r["name"], XML_NAME="", NEWSSUB=sub, HEADLINE=r["text"][:240], MORE=r["text"] if len(r["text"]) > 240 else "", CATEGORYNAME=c or "Company Update", SUBCATNAME=s or "General", ATTACHMENTNAME=r["att"], NEWS_DT=at, DT_TM=at, News_submission_dt=at[:19], DissemDT=at, PDFFLAG=0, CRITICALNEWS=0, ANNOUNCEMENT_TYPE="C", QUARTER_ID=None, FILESTATUS="N", Fld_Attachsize=None, AGENDA_ID=None, NSURL="", AUDIO_VIDEO_FILE=None, _FEED=1)
def _filings(p):
    g = lambda k, z="": str(p.get(k) if p.get(k) is not None else z); d = _dt.datetime.strptime(g("strPrevDate"), "%Y%m%d").date(); e = min(_dt.datetime.strptime(g("strToDate"), "%Y%m%d").date(), ist().date()); R = []
    if d < _dt.date(2027, 1, 2): d = _dt.date(2027, 1, 2); REF["short"] = 1      # the feed is saved since 2 Jan 2027; earlier days are in our stores
    while d <= e: R += _day(d); d += _dt.timedelta(days=1)
    c = g("strScrip"); R = [r for r in R if (r["code"] == c if c else True) and (r["code"][:1] == "5" if g("strType", "C") == "C" else True)]; cat, sub = g("strCat", "-1"), g("subcategory", "-1")
    T = [_row(r) for r in sorted(R, key=lambda r: r["at"], reverse=True)]; n = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
    if cat not in ("-1", ""): T = [t for t in T if n(t["CATEGORYNAME"]) == n(cat)]
    if sub not in ("-1", ""): T = [t for t in T if n(t["SUBCATNAME"]) == n(sub)]
    k = max(1, int(g("pageno", "1") or 1)); return {"Table": T[(k - 1) * 50:k * 50], "Table1": [{"ROWCNT": len(T)}]}
# ---- results of one quarter
def _page(code, q, d):
    r = _S.get(f"{OLD}corporates/Results.aspx?Code={code}&qtr={float(q):.2f}" + ("&RType=D" if d else ""), timeout=40); time.sleep(.5)
    if not r.ok: return "", []
    R = [[_tx(c) for c in re.findall(r"(?s)<t[dh][^>]*>((?:(?!<t[dh]\b).)*?)</t[dh]>", x)] for x in re.findall(r"(?s)<tr[^>]*>((?:(?!<tr\b).)*?)</tr>", r.text)]; t = next((x[-1] for x in R if x and x[0].startswith("Result Type")), "")
    i = next((i for i, x in enumerate(R) if x and x[0] == "Description"), None); o = []
    if i is None or "million" not in " ".join(R[i]): return t, []
    for x in R[:i] + R[i + 1:]:
        if x and (x[-1] == "Notes" or x[0].startswith("Note")): break
        if len(x) >= 2 and x[0] and x[1]: o.append((x[0], x[1]))
    return t, o if len(o) > 8 else []
def _results(code, q, cons):
    """The page's 'Result Type' names the OTHER view one can switch to, not the one shown (checked on TCS, Reliance, HDFC Bank, 2 Jan 2027). Nothing named = the company files only standalone."""
    k = ("res", str(code), f"{float(q):.2f}")
    if k not in _C or time.time() - _C[k][0] > 60: _C[k] = (time.time(), *_page(code, q, False))
    _, t, o = _C[k]; shown = "consolidated" if t == "Standalone" else "standalone"
    if shown == ("consolidated" if cons else "standalone"): return o
    return _page(code, q, True)[1] if t else []
# ---- companies and prices
def _prices():
    if "px" in _C: return _C["px"]
    d = ist().date()
    for k in range(9):
        if d.weekday() < 5 and not (k == 0 and ist().hour < 17):
            r = _S.get(f"{WWW}download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_{d:%Y%m%d}_F_0000.CSV", timeout=60)
            if r.ok and r.text[:6] == "TradDt": _C["px"] = (d.isoformat(), {x["FinInstrmId"]: x for x in csv.DictReader(io.StringIO(r.text))}); return _C["px"]
        d -= _dt.timedelta(days=1)
    raise ConnectionError("403: Forbidden (and no daily price file)")
def _companies(p):
    """Code, name, ISIN, group of every company that traded, with our last market value moved by the price change since. A jump beyond a day's limits (bonus, split) leaves the value as it was."""
    if "cos" not in _C:
        d, X = _prices(); rd = lambda f: json.loads(open(_os.path.join(_root(), f)).read()) if _os.path.exists(_os.path.join(_root(), f)) else {}; M = rd("store/mcap/mcap.json"); A = rd("store/mcap/asof.json").get("close", {}); o = []
        for c, x in X.items():
            if x["SctySrs"].strip() in ("F", "G", "IF", "E"): continue      # bonds, gold bonds, trusts and funds: not in BSE's list of shares
            i = x["ISIN"]; v = M.get(i) or {}; m = v.get("m"); p0 = A.get(i); p1 = float(x["ClsPric"] or 0); q = p1 / p0 if p0 and p1 else 1.; m = round(m * (q if .6 < q < 1.6 else 1.), 2) if m else None
            o.append({"SCRIP_CD": c, "Scrip_Name": x["FinInstrmNm"].strip(), "Issuer_Name": x["FinInstrmNm"].strip(), "scrip_id": x["TckrSymb"].strip(), "Status": "Active", "GROUP": x["SctySrs"].strip(), "FACE_VALUE": None, "ISIN_NUMBER": i, "INDUSTRY": None, "Segment": "Equity", "NSURL": "", "Mktcap": m if m is not None else ""})
        h = {r["SCRIP_CD"] for r in o}      # listed but not traded that day: kept from our own list, as it was
        o += [{"SCRIP_CD": v["s"], "Scrip_Name": v["n"], "Issuer_Name": v["n"], "scrip_id": v["n"], "Status": "Active", "GROUP": v["g"], "FACE_VALUE": None, "ISIN_NUMBER": i, "INDUSTRY": None, "Segment": "Equity", "NSURL": "", "Mktcap": v["m"] if v["m"] is not None else ""} for i, v in M.items() if str(v["s"]) not in h]; _C["cos"] = o
    g = str(p.get("Group") or "").upper(); c = str(p.get("scripcode") or ""); return [r for r in _C["cos"] if (not g or r["GROUP"] == g) and (not c or r["SCRIP_CD"] == c)]
def _quote(c):
    x = _prices()[1].get(str(c))
    if not x: raise ConnectionError("403: Forbidden (not in the daily price file)")
    return {"Header": {"PrevClose": x["PrvsClsgPric"], "Open": x["OpnPric"], "High": x["HghPric"], "Low": x["LwPric"], "LTP": x["ClsPric"]}}
def _other(path, p):
    if path == "AnnSubCategoryGetData": return _filings(p)
    if path == "Corp_detailedResult_Transpose_ng": return {"table1": [{"fld_desc": a, "Value": b} for a, b in _results(p.get("Scrip_cd"), p.get("Qtr"), False)]}
    if path == "Corp_BSEDnBResults_SEBI_Consolidated_Res_ng": return [{"Description": a, "Amount": b} for a, b in _results(p.get("strscripcd"), p.get("strtype"), True)] if not p.get("strresultType") else []
    if path == "ListofScripData": return _companies(p)
    if path == "getScripHeaderData": return _quote(p.get("scripcode"))
    return None
class BSE(_BSE):
    def __init__(self, *a, **k):
        super().__init__(*a, **k); real = self.session.get; api = self.api_url
        def get(url, params=None, **kw):
            if not ON or not str(url).startswith(api): return real(url, params=params, **kw)
            path = url[len(api):].strip("/").split("/")[0].split("?")[0]; p = dict(params or {})
            if "?" in url: p = {**dict(_qsl(url.split("?", 1)[1], keep_blank_values=True)), **p}
            if not refused():
                r = real(url, params=params, **kw)
                if r.status_code != 403:
                    if path == "AnnSubCategoryGetData" and r.ok:
                        try: j = r.json(); [t.__setitem__("NEWSID", nid(t.get("ATTACHMENTNAME") or "", t["NEWSID"])) for t in j.get("Table") or [] if (t.get("NEWS_DT") or "")[:10] >= CUT]; return _Ans(j)
                        except ValueError: pass
                    return r
                REF["t"] = time.time(); REF["n"] += 1
                if REF["n"] == 1: print("BSE's data address refuses (403): using its public feed and pages", flush=True)
            j = _other(path, p); return _Ans(j) if j is not None else _Ans({}, 403)
        self.session.get = get
