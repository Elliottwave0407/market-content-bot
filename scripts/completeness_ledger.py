"""Completeness ledger (7 Dec 2026). usage: python3 scripts/completeness_ledger.py
One row per company (store/coverage/universe_results.json, built nightly by universe_coverage.py), five data types:
results, balance, concall, ppt, ar. Every type is either 'ok' or carries a reason code and a retry rule, so that nothing is ever just 'missing'.
Reasons marked (inferred) come from exchange group, trading activity and filing lists, not from a filing that says so.
Writes store/coverage/ledger.json (rows) and store/coverage/ledger_summary.json (counts by type and reason). Refuses to write if the universe file is short."""
import os, sys, json, glob, gzip, csv, collections
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
S = os.path.join(ROOT, "store")
C = os.path.join(S, "coverage")
u = json.load(open(os.path.join(C, "universe_results.json")))
cos = u["companies"]
if len(cos) < 5000:
    print("PROBLEM: universe file short", len(cos)); sys.exit(1)
mc = json.load(open(os.path.join(S, "mcap", "mcap.json")))


def jl(p):
    try:
        for l in open(p, encoding="utf-8", errors="ignore"):
            l = l.strip()
            if l:
                try: yield json.loads(l)
                except Exception: pass
    except FileNotFoundError:
        return


# traded in the latest 30 price files
traded = set()
for f in sorted(glob.glob(os.path.join(S, "prices", "d", "*.csv.gz")))[-30:]:
    for r in csv.reader(gzip.open(f, "rt")):
        if len(r) > 3: traded.add(r[2])
# BSE result filings (any, and with a PDF attachment)
fil_codes, pdf_codes = set(), set()
for x in jl(os.path.join(S, "result_events", "bse_raw.jsonl")):
    c_ = str(x.get("code")); fil_codes.add(c_)
    if x.get("att"): pdf_codes.add(c_)
# recent listing: present in the newest price file but absent from the file about 150 days back
_pf = sorted(glob.glob(os.path.join(S, "prices", "d", "*.csv.gz")))
old_traded = set()
if len(_pf) > 160:
    for r in csv.reader(gzip.open(_pf[-110], "rt")):
        if len(r) > 3: old_traded.add(r[2])
# balance sheets held
bal = {r.get("isin") for r in jl(os.path.join(S, "balance", "numbers.jsonl")) if r.get("n")} | {r.get("isin") for r in jl(os.path.join(S, "balance_pdf", "numbers.jsonl")) if r.get("n")}      # a period row with no numbers is not a balance sheet we hold
pdf_res = {r.get("isin") for r in jl(os.path.join(S, "results_bse_pdf", "numbers.jsonl"))}      # read from result PDFs after the nightly universe file was built
# concall transcripts filed on an exchange (by BSE code or NSE symbol), any month
cf_codes, cf_syms = set(), set()
for f in glob.glob(os.path.join(S, "concall_filings", "*.jsonl")):
    for r in jl(f):
        if r.get("code"): cf_codes.add(str(r["code"]))
for r in jl(os.path.join(C, "..", "concall_coverage", "nse_filings.jsonl")):
    for k in ("sym", "symbol"):
        if r.get(k): cf_syms.add(r[k])
for r in jl(os.path.join(S, "concall_coverage", "missing.jsonl")):
    if r.get("code"): cf_codes.add(str(r["code"]))
    if r.get("sym"): cf_syms.add(r["sym"])
BANKISH = ("bank", "insurance", "finance", "financial", "nbfc", "housing finance", "capital")
SME_G = {"M", "MT", "MS"}
RESTRICTED = {"Z": "BSE group Z (listing non-compliance)", "ZP": "BSE group ZP (listing non-compliance)", "R": "BSE group R", "T": "BSE trade-for-trade group", "XT": None, "P": "BSE group P (partly paid)"}

rows = []; summ = collections.defaultdict(collections.Counter)
for r in cos:
    i = r["isin"]; m = mc.get(i, {}); g = m.get("g"); code = m.get("s"); sme = "BSE SME" in r["seg"] or "NSE SME" in r["seg"]
    active = i in traded
    d = {}
    # results
    if r["results"] or i in pdf_res:
        r["results"] = True
        d["results"] = ["ok", ""]
    elif not active:
        d["results"] = ["gap", "not_trading_30d (inferred: suspended or delisted): check weekly"]
    elif code and str(code) in pdf_codes:
        d["results"] = ["gap", "result_pdf_filed_not_yet_read: bulk reader retries (half-year SME, scanned, unusual layout)"]
    elif code and str(code) in fil_codes:
        d["results"] = ["gap", "result_filing_has_no_pdf: retry weekly"]
    elif old_traded and i not in old_traded:
        d["results"] = ["gap", "recently_listed_first_result_not_yet_due: retry nightly"]
    elif g in ("Z", "ZP"):
        d["results"] = ["gap", "no_result_filing_since_apr_2024, bse_group_z (inferred non-compliant): retry weekly"]
    elif r["seg"] == ["NSE mainboard"] or r["seg"] == ["NSE SME"]:
        d["results"] = ["gap", "nse_only_no_integrated_filing_read: retry nightly"]
    else:
        d["results"] = ["gap", "no_result_filing_on_bse_since_apr_2024 (inferred: not filing, exempt or suspended): retry weekly"]
    # balance
    if i in bal:
        d["balance"] = ["ok", ""]
    elif not r["results"]:
        d["balance"] = ["gap", "no_result_filing_yet: follows results"]
    elif sme:
        d["balance"] = ["gap", "sme_half_yearly_balance_sheet_reader_pending"]
    elif "NSE mainboard" not in r["seg"]:
        d["balance"] = ["gap", "bse_only_balance_reader_pending"]
    else:
        d["balance"] = ["gap", "no_nse_integrated_filing_listed: balance sheet to be read from the result PDF (reader pending)"]
    # concall
    if r["concall"]:
        d["concall"] = ["ok", ""]
    elif (code and str(code) in cf_codes) or (r.get("sym") and r["sym"] in cf_syms):
        d["concall"] = ["gap", "transcript_filed_not_yet_read: retry nightly"]
    else:
        d["concall"] = ["gap", "no_transcript_in_filings_we_hold (listing covers recent months only; not proof the company holds no calls)"]
    # presentations
    if r["ppt"]:
        d["ppt"] = ["ok", ""]
    elif r.get("ppt_tried"):
        d["ppt"] = ["gap", "deck_filed_not_readable (image-only slides, no download or empty): image reader retry"]
    else:
        d["ppt"] = ["gap", "none_in_listings_we_hold (not proof none exists)"]
    # annual report
    if r["ar_read"]:
        d["ar"] = ["ok", ""]
    elif r["ar_listed"]:
        d["ar"] = ["gap", "listed_not_read (unread, partial or scanned): ar-read/ar-deep retry"]
    else:
        if old_traded and i not in old_traded: d["ar"] = ["gap", "recently_listed_first_annual_report_not_yet_due: retry weekly"]
        elif not active: d["ar"] = ["gap", "not_trading_30d_no_annual_report_found: retry weekly"]
        else: d["ar"] = ["gap", "no_annual_report_filing_found_in_listing: retry weekly"]
    for k, (st, why) in d.items():
        summ[k]["ok" if st == "ok" else why.split(":")[0].split(" (")[0]] += 1
    rows.append({"isin": i, "sym": r.get("sym"), "name": r["name"], "seg": r["seg"], "grp": g, "d": d})

json.dump({"n": len(rows), "rows": rows}, open(os.path.join(C, "ledger.json"), "w"), separators=(",", ":"))
json.dump({k: dict(v.most_common()) for k, v in summ.items()}, open(os.path.join(C, "ledger_summary.json"), "w"), indent=1)
for k, v in summ.items():
    print(k)
    for a, b in v.most_common(): print("  ", b, a)
