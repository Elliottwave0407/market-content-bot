"""Standalone probe (12 Dec 2026): the 289 companies with 'no annual report in listing' and the 254 with 'no BSE result since Apr 2024'.
For each BSE code read ALL announcements since 2024-04-01 (any category) and ComHeader meta, then separate
 our_miss_ar_filed / our_miss_result_filed (headline says annual report / results and carries an attachment, but our listing missed it)
 vs company_filed_nothing_of_that_type vs no_announcements_at_all (not listed long / suspended) vs instrument_not_company (ETF, PP, PS ...).
Writes store/coverage/ar_result_gap_probe.json. Listing only; touches no other store."""
import json, os, sys, re, time, datetime as dt, collections
sys.path.insert(0, "scripts")
from concurrent.futures import ThreadPoolExecutor
from ci_out import p, publish
from bse import BSE
L = json.load(open("store/coverage/ledger_v2.json"))["rows"]
mc = json.load(open("store/mcap/mcap.json"))
AR_G = [r for r in L if r["s"]["ar"] == "no_annual_report_filing_found_in_listing"]
RS_G = [r for r in L if r["s"]["results"] == "no_result_filing_on_bse_since_apr_2024"]
rows = {}
for r in AR_G: rows.setdefault(r["isin"], {"r": r, "want": set()})["want"].add("ar")
for r in RS_G: rows.setdefault(r["isin"], {"r": r, "want": set()})["want"].add("results")
p("companies", len(rows), "ar gap", len(AR_G), "result gap", len(RS_G))
ARX = re.compile(r"annual report|annual general meeting|\bagm\b|reg(?:ulation)?\.? ?34", re.I)
RSX = re.compile(r"financial result|unaudited|audited|results? for|quarter(?:ly)? (?:ended|result)|half[ -]year|year ended", re.I)
INST = re.compile(r"(PP|PS|CCPS|PCCPS|RE\d*|ETF|BEES|IETF|NIFTY|SENSEX|MOM\d+|MOM|GOLD|LIQUID)$")
T0 = time.time(); BUDGET = 50
today = dt.date.today(); frm = dt.date(2024, 4, 1)
wins = []; a = frm
while a <= today:
    b = min(a + dt.timedelta(days=364), today); wins.append((a, b)); a = b + dt.timedelta(days=1)
D = lambda d: dt.datetime.combine(d, dt.time())
def meta_keep(m):
    out = {}
    if isinstance(m, dict):
        for k, v in m.items():
            if isinstance(v, (str, int, float)) and len(str(v)) < 90: out[k] = v
    return out
def work(item):
    isin, o = item; r = o["r"]; code = (mc.get(isin) or {}).get("s")
    if (time.time() - T0) / 60 > BUDGET: return isin, None
    seen = set(); n = 0; ar = []; rs = []; first = None; err = 0; cats = collections.Counter(); meta = {}
    try:
        with BSE(download_folder="/tmp") as b:
            try: meta = meta_keep(b.equityMetaInfo(code))
            except Exception as e: meta = {"err": type(e).__name__}
            for a_, b_ in wins:
                pg = 1
                while pg <= 40:
                    data = None
                    for att in range(3):
                        try: data = b.announcements(page_no=pg, from_date=D(a_), to_date=D(b_), scripcode=code); break
                        except Exception: time.sleep(2 + 3 * att)
                    if data is None: err += 1; break
                    t = data.get("Table") or []; new = 0
                    for x in t:
                        k = x.get("NEWSID")
                        if k in seen: continue
                        seen.add(k); new += 1; n += 1
                        d_ = (x.get("NEWS_DT") or "")[:10]
                        if first is None or d_ < first: first = d_
                        cats[x.get("CATEGORYNAME")] += 1
                        h = ((x.get("NEWSSUB") or "") + " " + (x.get("HEADLINE") or ""))[:300]
                        row = {"d": d_, "cat": x.get("CATEGORYNAME"), "sub": x.get("SUBCATNAME"), "h": h[:140], "att": bool(x.get("ATTACHMENTNAME"))}
                        if ARX.search(h) or "annual" in str(x.get("SUBCATNAME") or "").lower(): ar.append(row)
                        if x.get("CATEGORYNAME") == "Result" or RSX.search(h): rs.append(row)
                    if not new: break
                    pg += 1; time.sleep(0.2)
    except Exception as e:
        err += 1
    name = r["name"]
    inst = not isin.startswith("INE")
    def cls(rowsx, want):
        withatt = [x for x in rowsx if x["att"]]
        if inst: return "instrument_not_company", []
        if n == 0: return "no_announcements_at_all_since_apr_2024", []
        if want == "ar":
            true_ar = [x for x in withatt if re.search(r"annual report", x["h"], re.I) and not re.search(r"secretarial|disclosure|compliance|notice of|intimation|newspaper|book closure|record date|dividend", x["h"], re.I)]
            if true_ar: return "OUR_MISS_annual_report_filed_with_attachment", true_ar
            agm = [x for x in withatt if x["cat"] == "AGM/EGM" and re.search(r"notice", x["h"], re.I)]
            if agm: return "agm_notice_filed_annual_report_may_be_inside", agm
            if [x for x in rowsx if re.search(r"agm|annual general", x["h"], re.I)]: return "agm_held_no_report_attachment_found", []
            return "company_filed_no_annual_report", []
        else:
            real = [x for x in withatt if x["cat"] == "Result" and re.search(r"financial result", str(x["sub"] or ""), re.I)]
            if real: return "OUR_MISS_result_filed_with_attachment", real
            part = [x for x in rowsx if x["cat"] == "Result"]
            if part: return "result_category_filing_without_attachment", part
            return "company_filed_no_result", []
    out = {"name": name, "code": code, "isin": isin, "all_ann": n, "first_ann": first, "errs": err, "cats": dict(cats.most_common(6)), "meta": meta}
    if "ar" in o["want"]: c_, ev = cls(ar, "ar"); out["ar_cls"] = c_; out["ar_n"] = len(ev); out["ar_sample"] = ev[:4]
    if "results" in o["want"]: c_, ev = cls(rs, "res"); out["res_cls"] = c_; out["res_n"] = len(ev); out["res_sample"] = ev[:4]
    p(name[:24], code, "ann", n, out.get("ar_cls", ""), out.get("res_cls", ""))
    return isin, out
res = {}
with ThreadPoolExecutor(3) as ex:
    for isin, out in ex.map(work, list(rows.items())):
        if out: res[isin] = out
S = {"ar": dict(collections.Counter(v["ar_cls"] for v in res.values() if "ar_cls" in v)), "results": dict(collections.Counter(v["res_cls"] for v in res.values() if "res_cls" in v)), "done": len(res), "of": len(rows), "errs": sum(1 for v in res.values() if v["errs"])}
p("SUMMARY", S)
os.makedirs("store/coverage", exist_ok=True)
json.dump({"summary": S, "rows": res}, open("store/coverage/ar_result_gap_probe.json", "w"), indent=0)
publish()
