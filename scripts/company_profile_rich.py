"""Rich company profile page (prototype, 30 Nov 2026): everything the stores hold on one company, as one self-contained HTML page.
Built first for Tipco Engineering India (BSE SME, listed 1 Apr 2026; half-yearly filer; 2 concalls, 1 annual report read in full).
usage: python3 scripts/company_profile_rich.py INE1U6D01014 OUT.html
Loads: annual_report_deep, concall_facts (all calls), ppt_facts, prices (BSE), mcap, ESM list/history. Half-year financials for this prototype are
the company's own presentation figures (FIN below), each with its source. No buy/sell view; facts, arithmetic and the company's own claims only."""
import sys, os, json, glob, gzip, html, bisect
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store") + "/"
ISIN = sys.argv[1]; OUT = sys.argv[2]
e = lambda s: html.escape(str(s if s is not None else ""))
def jl(path):
    for l in open(path):
        l = l.strip()
        if l:
            try: yield json.loads(l)
            except Exception: pass

AR = json.load(open(R + f"annual_report_deep/{ISIN}_2026.json"))["facts"]
BIZ = AR["business"]
NAME = "Tipco Engineering India Ltd"; CODE = "544740"
MC = json.load(open(R + "mcap/mcap.json"))[ISIN]
CALLS = {}
for f in sorted(glob.glob(R + "concall_facts/*.jsonl")):
    for r in jl(f):
        if r.get("code") == CODE: CALLS[r["day"]] = r
PPT = {}
for f in sorted(glob.glob(R + "ppt_facts/*.jsonl")):
    for r in jl(f):
        if r.get("isin") == ISIN: PPT[r["day"]] = r
ESM_NOW = json.load(open(R + "esm/bse_latest.json")); ESM_NOTICE = ESM_NOW.get("notice")
ESM_ROW = ESM_NOW["list"].get(ISIN) if isinstance(ESM_NOW["list"], dict) else None
ESM_EV = [x for x in json.load(open(R + "esm_history/bse_events.json")) if x.get("isin") == ISIN]

# ---- prices (BSE close, column 8)
ser = []
for f in sorted(glob.glob(R + "prices/d/*_B.csv.gz")):
    d = os.path.basename(f)[:10]
    if d < "2026-04-01": continue
    for l in gzip.open(f, "rt"):
        a = l.split(",")
        if len(a) > 9 and a[3] == CODE:
            ser.append((d, float(a[8]), float(a[6]), float(a[7]))); break
ds = [s[0] for s in ser]
PX = ser[-1][1]; PXD = ser[-1][0]; FIRST = ser[0]
HI = max(ser, key=lambda x: x[2]); LO = min(ser, key=lambda x: x[3])
def after(base_i, k):
    return None if base_i + k >= len(ser) else (ser[base_i + k][1] / ser[base_i][1] - 1) * 100
def base_idx(day, after_close):
    i = bisect.bisect_left(ds, day); i = min(i, len(ds) - 1)
    return i if after_close else max(i - 1, 0)

# ---- half-yearly financials from the company's presentations (Rs Cr). H1 FY26 = FY26 minus H2 FY26 (both in the 20 Jun presentation).
FIN = {"H1 FY26": dict(inc=146.07 - 95.81, ebitda=38.90 - 25.24, pat=25.31 - 16.73), "H2 FY26": dict(inc=95.81, ebitda=25.24, pat=16.73), "H1 FY27": dict(inc=74.02, ebitda=23.49, pat=16.50)}
for v in FIN.values(): v["opm"] = v["ebitda"] / v["inc"] * 100
FY26 = dict(inc=146.07, ebitda=38.90, pat=25.31, opm=26.63)
def g(a, b): return None if not b else (a / b - 1) * 100
n0 = lambda v: "-" if v is None else f"{v:,.0f}"
n1 = lambda v: "-" if v is None else f"{v:,.1f}"
DL = lambda d: f"{int(d[8:])} " + ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][int(d[5:7])]
pc = lambda v: "-" if v is None else f"{v:+,.0f}%"
cl = lambda v: "" if v is None else ("up" if v > 0 else "dn" if v < 0 else "")
c, p, y = FIN["H1 FY27"], FIN["H2 FY26"], FIN["H1 FY26"]
def frow(lab, k, fmt=n0):
    return f'<tr><th scope="row">{lab}</th><td>{fmt(c[k])}</td><td>{fmt(p[k])}</td><td>{fmt(y[k])}</td><td class="{cl(g(c[k], p[k]))}">{pc(g(c[k], p[k]))}</td><td class="{cl(g(c[k], y[k]))}">{pc(g(c[k], y[k]))}</td></tr>'
pts = lambda a, b: f"{a - b:+.1f}pt"
FTAB = (frow("Income", "inc") + frow("EBITDA", "ebitda") +
        f'<tr><th scope="row">Margin</th><td>{c["opm"]:.1f}%</td><td>{p["opm"]:.1f}%</td><td>{y["opm"]:.1f}%</td><td>{pts(c["opm"], p["opm"])}</td><td>{pts(c["opm"], y["opm"])}</td></tr>' + frow("Profit", "pat"))
ttm = FIN["H2 FY26"]["pat"] + FIN["H1 FY27"]["pat"]
PE_TTM = MC["m"] / ttm; PE_FY = MC["m"] / FY26["pat"]; SHARES = MC["m"] / PX   # Cr shares implied by market cap / close

def bars(key, title, color, fmt=None):
    fmt = fmt or n0
    labs = list(FIN); vals = [FIN[k][key] for k in labs]; mx = max(vals)
    W, H, pad, base = 300, 118, 14, 92; bw = (W - 2 * pad) / len(labs); out = []
    for i, (lab, v) in enumerate(zip(labs, vals)):
        x = pad + i * bw + bw * 0.2; w = bw * 0.6; h = max(2, v / mx * 62); last = i == len(labs) - 1
        out.append(f'<rect x="{x:.1f}" y="{base - h:.1f}" width="{w:.1f}" height="{h:.1f}" rx="2" fill="{color if last else "var(--bar)"}"/>')
        out.append(f'<text x="{x + w / 2:.1f}" y="{base - h - 5:.1f}" text-anchor="middle" class="bv{" bl" if last else ""}">{fmt(v)}</text>')
        out.append(f'<text x="{x + w / 2:.1f}" y="{base + 15}" text-anchor="middle" class="bx">{lab}</text>')
    return f'<figure><figcaption>{title}</figcaption><svg viewBox="0 0 {W} {H + 4}" role="img" aria-label="{title} by half-year">{"".join(out)}</svg></figure>'
for v in FIN.values(): v["npm"] = v["pat"] / v["inc"] * 100
pcf = lambda v: f"{v:.1f}%"
CHARTS = (bars("inc", "Total income", "var(--c1)") + bars("ebitda", "EBITDA", "var(--c2)") + bars("pat", "Net profit", "var(--c3)") +
          bars("opm", "EBITDA margin %", "var(--c2)", pcf) + bars("npm", "Net profit margin %", "var(--c3)", pcf))

# ---- price chart
def pxchart():
    W, H, L, Rr, T, B = 640, 250, 40, 14, 14, 26
    lo, hi = 0, 450
    X = lambda i: L + (W - L - Rr) * i / (len(ser) - 1); Y = lambda v: T + (H - T - B) * (1 - (v - lo) / (hi - lo))
    pts_ = " ".join(f"{X(i):.1f},{Y(s[1]):.1f}" for i, s in enumerate(ser))
    grid = "".join(f'<line x1="{L}" x2="{W - Rr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="gl"/><text x="{L - 6}" y="{Y(v) + 3:.1f}" text-anchor="end" class="ax">{v}</text>' for v in (0, 100, 200, 300, 400))
    months = {}
    for i, s in enumerate(ser): months.setdefault(s[0][:7], i)
    mt = "".join(f'<text x="{X(i):.1f}" y="{H - 8}" class="ax" text-anchor="start">{["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][int(m[5:])]}</text>' for m, i in months.items())
    ev = []
    for lab, d in (("H2 FY26 results", "2026-05-26"), ("H1 FY27 results", "2026-11-12")):
        i = bisect.bisect_left(ds, d); ev.append(f'<line x1="{X(i):.1f}" x2="{X(i):.1f}" y1="{T}" y2="{H - B}" class="ev"/><circle cx="{X(i):.1f}" cy="{Y(ser[i][1]):.1f}" r="3.5" class="evd"/>')
    li = X(0); ei = len(ser) - 1
    end = f'<circle cx="{X(ei):.1f}" cy="{Y(PX):.1f}" r="4" class="endd"/><text x="{X(ei) - 8:.1f}" y="{Y(PX) - 9:.1f}" text-anchor="end" class="bl2">₹{PX:,.0f}</text>'
    st = f'<text x="{li + 8:.1f}" y="{Y(FIRST[1]) - 10:.1f}" class="ax">listing close ₹{FIRST[1]:,.0f}</text>'
    return f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Closing price since listing">{grid}{"".join(ev)}<polyline points="{pts_}" class="ln"/>{end}{st}{mt}</svg>'
PXSVG = pxchart()
reacts = []
for lab, day, late in (("H2 FY26 results", "2026-05-26", True), ("H1 FY27 results", "2026-11-12", True)):
    i = base_idx(day, late)
    reacts.append(f'<tr><th scope="row">{lab}<br><small>filed {day[8:]} {["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][int(day[5:7])]}</small></th><td>₹{ser[i][1]:,.0f}</td>' +
                  "".join(f'<td class="{cl(after(i, k))}">{pc(after(i, k))}</td>' for k in (1, 5, 20)) + "</tr>")
REACT = "".join(reacts)

# ---- claims then and now (each row: what was said, what records show)
def call_items(day, cat):
    return [x["statement"] for x in CALLS.get(day, {}).get("items", []) if x["cat"] == cat]
D1, D2 = "2026-06-03", "2026-11-28"
def sv(day, cat, n=0):
    try: return call_items(day, cat)[n]
    except Exception: return ""
THEN_NOW = [
    ("Order book", "₹60–70 Cr (3 Jun call). ₹76 Cr at 31 Mar (annual report).", "Tipco standalone “more than ₹100 Cr”; Ranks and Hanutech about ₹30 Cr each (28 Nov call).", "Up from ₹76 Cr at March by management's own account. No order-book figure is filed with the results."),
    ("Pune plant", "₹40 Cr new facility; 25% running in FY27, 75% in FY28 (3 Jun call, annual report).", "Leased shed in Pune (letter of intent), starting 1 March; Satara land bought for ₹7.15 Cr; total capex plan about ₹60 Cr (28 Nov call).", "The plan changed from a new Pune facility to a leased shed plus Satara land. Start now March 2027."),
    ("Sonipat utilisation", "About 80% (3 Jun call). 89% for FY26 (annual report).", "About 70% (28 Nov call).", "Three different numbers for the same plant; the 89% is a full-year figure, the others are spot."),
    ("Revenue outlook", "FY27 topline above ₹180 Cr; long-term aspiration ₹1,000 Cr (annual report).", "FY28 run rate of ₹300 Cr “easily achievable”; PAT ₹100–150 Cr by FY29 called ambitious (28 Nov call).", "H1 FY27 income is ₹74 Cr, 41% of ₹180 Cr. Management says the second half is always stronger."),
    ("Margin", "Margin expansion from mix: customised systems, defence, exports (3 Jun call).", "Margins in a band, north of 20% for all three entities (28 Nov call).", "Delivered so far: EBITDA margin 26.3% in H2 FY26 and 31.7% in H1 FY27."),
    ("Defence", "DRDO/HEMRL trials done, vendor recommendation (3 Jun). Pilot order ₹45 lakh (annual report).", "Vendor approval for the defence subsidiary. Semiconductor and defence orders ₹9 Cr, expected 4–5x in 3–4 months (28 Nov call).", "The 4–5x claim falls due around March 2027."),
    ("IPO money", "₹48 Cr unspent at 31 Mar, held in escrow (annual report and presentation).", "Short-term borrowings repaid ₹34.8 Cr in H1 FY27; total borrowings ₹10.6 Cr at 30 Sep (28 Nov call).", "Matches the stated use: debt repayment and working capital."),
]
TN = "".join(f'<div class="tn"><h3>{e(a)}</h3><p><b>June</b>{e(b)}</p><p><b>November</b>{e(c_)}</p><p class="rec"><b>Records</b>{e(d)}</p></div>' for a, b, c_, d in THEN_NOW)
DUE = [
    ("Semiconductor and defence order book 4–5x from ₹9 Cr", "by about Mar 2027", "28 Nov call"),
    ("Pune leased facility operating from 1 March; adds 30–40% growth in FY28", "1 Mar 2027", "28 Nov call"),
    ("FY27 topline above ₹180 Cr", "FY27 results, May 2027", "Annual report"),
    ("Combined PAT of Hanutech and Ranks about ₹10 Cr in FY27", "FY27", "28 Nov call"),
    ("FY28 revenue run rate ₹300 Cr", "FY28", "28 Nov call"),
    ("PAT ₹100–150 Cr by FY29 (management: ambitious)", "FY29", "28 Nov call"),
]
DUEH = "".join(f"<li><span>{e(a)}</span><em>{e(b)} · {e(s)}</em></li>" for a, b, s in DUE)

# ---- governance and risk (annual report, auditor, filings)
GOV = [
    ("Surveillance", f"On the BSE Enhanced Surveillance list, Stage I, since {ESM_EV[0]['d'][8:]} Apr 2026; still listed in BSE notice {ESM_NOTICE}." if ESM_EV else "Not on the BSE surveillance list."),
    ("Auditor observations", "The auditor says interest-free, repayable-on-demand loans of ₹2.4 Cr granted in FY26 to relatives of directors and a director-linked firm (balance ₹2.7 Cr at 31 Mar) are prejudicial to the company. Rent paid to a director-linked firm is not at arm's length. Also noted: late registration of charges with the ROC, delays in statutory dues, internal audit to be strengthened."),
    ("Related-party flows", f"FY26: Tipco bought ₹7.3 Cr of goods from Hanutech (a director's proprietorship) and ₹2.8 Cr from KR Industries (a director's relative). It sold immovable property to its Chairman and his co-promoter for ₹18.7 Cr, at independent valuation."),
    ("People changes", "Independent director resigned 7 Apr 2026, six days after listing. CFO resigned 16 Apr; new CFO from 27 Apr. Statutory auditor resigned 18 Aug 2026; a new auditor is proposed for five years. Remuneration ceilings for the Chairman and the whole-time director were doubled from 1 Apr 2026 (proposed in the annual report)."),
    ("Deal with the promoter group", "Ranks Precision becomes a 100% subsidiary and Hanutech's business is acquired, both from the promoter group, paid for from a preferential issue. Valuer reports, audit committee and board approvals are in place; related parties do not vote on the postal ballot (28 Nov call)."),
    ("Dilution", f"Preferential issue at ₹283 a share: 9.9 lakh shares plus 50 lakh warrants (25% paid upfront), ₹169 Cr in total (9.9 + 50 lakh shares × ₹283 = ₹169.5 Cr). Together 59.9 lakh shares, about {59.9e5 / (SHARES * 1e7) * 100:.0f}% of the roughly {SHARES:.2f} Cr shares implied by market cap divided by price, if none are in that count yet. Promoter stake {AR['governance']['promoter_holding_pct']}% in the annual report; the call puts it at 35.34% rising to 39.91% on a fully diluted basis, promoter group 51.70%."),
    ("Other", "Income-tax demand of ₹0.7 Cr under appeal in the High Court (FY23); GST penalty ₹0.75 Cr paid under protest; bank guarantees ₹3.2 Cr. No insolvency proceedings."),
]
GOVH = "".join(f"<div><dt>{e(a)}</dt><dd>{e(b)}</dd></div>" for a, b in GOV)

MIX = [("Paint and coating share of revenue (FY24 to FY26)", "88%", "60%"), ("Export share (FY23 to FY26)", "2.6%", "7.1%"), ("Top ten clients' share (FY23 to FY26)", "96.8%", "67.2%")]
MIXH = "".join(f"<tr><th scope='row'>{e(a)}</th><td>{e(b)}</td><td>{e(d)}</td></tr>" for a, b, d in MIX)
PRODS = [("Mills", "Horizontal and vertical bead mills, attritor, basket, pug and ball mills: particle size reduction."), ("Dispersers", "High-speed, twin-shaft, triple-shaft and vacuum dispersers: mixing and de-agglomeration."),
         ("Homogenisers", "In-line and in-tank homogenisers, sigma mixers, liquid-powder mixers."), ("LexaMix series", "Mixers and turnkey skids for cosmetics, pharma, food, personal care and adhesives, made under a German partnership."),
         ("Custom systems", "Turnkey plants for paints, cement and construction chemicals; defence dispersion work with DRDO.")]
PRODH = "".join(f"<li><b>{e(a)}</b> {e(b)}</li>" for a, b in PRODS)
CUST = "Berger, Kansai Nerolac, Asian Paints, JK Maxx, JK Cement, UltraTech, MBT, Mapei, Sirca, Aditya Birla group, HEMRL (DRDO), ARCI"
cash = [("Operating cash flow, H1 FY27", "₹8.3 Cr", "against net profit of ₹16.5 Cr"), ("Trade receivables", "₹67 Cr → ₹48 Cr", "31 Mar to 30 Sep 2026"), ("Total borrowings", "₹41 Cr → ₹10.6 Cr", "31 Mar to 30 Sep 2026"),
        ("Inventory", "₹31 Cr → ₹21 Cr", "FY26"), ("Cash and bank, 31 Mar", "₹60 Cr", "of which ₹48 Cr IPO money in escrow"), ("Debt to equity", "1.13 → 0.41", "FY25 to FY26")]
CASHH = "".join(f"<div><dt>{e(a)}</dt><dd>{e(b)}<small>{e(c_)}</small></dd></div>" for a, b, c_ in cash)
facts = [("Employees", "101"), ("Promoter holding, 31 Mar", f"{AR['governance']['promoter_holding_pct']}%"), ("Sonipat utilisation, FY26", "89%"), ("Dividend", "none"), ("Clients", "26 states and UTs")]
FACTH = "".join(f"<div><dt>{e(a)}</dt><dd>{e(b)}</dd></div>" for a, b in facts)


# ---- as-of stamp, TTM, ratios
import datetime
BUILT = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)
TTM_INC = FIN["H2 FY26"]["inc"] + FIN["H1 FY27"]["inc"]; TTM_EB = FIN["H2 FY26"]["ebitda"] + FIN["H1 FY27"]["ebitda"]
TTM_OPM = TTM_EB / TTM_INC * 100; TTM_NPM = ttm / TTM_INC * 100
OCF, DE, ROE, ROCE, CURR, DSCR, EPS = 8.3, 0.41, 38.0, 27.1, 2.04, 5.53, 16.44   # annual report FY26 and 28 Nov call
OCF_PAT = OCF / FIN["H1 FY27"]["pat"] * 100
RAT = [("Market cap", f"₹{MC['m']:,.0f} Cr", "close " + DL(PXD)), ("P/E, last two halves", f"{PE_TTM:.0f}x", f"profit ₹{ttm:.1f} Cr"), ("P/E, FY26", f"{PE_FY:.0f}x", f"EPS ₹{EPS:.2f}"),
       ("EBITDA margin, TTM", f"{TTM_OPM:.1f}%", f"net margin {TTM_NPM:.1f}%"), ("ROE · ROCE, FY26", f"{ROE:.0f}% · {ROCE:.0f}%", "annual report"), ("Debt to equity", f"{DE:.2f}", f"borrowings ₹10.6 Cr at 30 Sep"),
       ("Cash from operations", f"{OCF_PAT:.0f}% of profit", "H1 FY27: ₹8.3 Cr vs ₹16.5 Cr"), ("Current ratio", f"{CURR:.2f}", f"debt service cover {DSCR:.1f}x")]
RATH = "".join(f'<div class="rt"><span>{e(a)}</span><b>{e(b)}</b><small>{e(c_)}</small></div>' for a, b, c_ in RAT)

# ---- nearest listed process-equipment makers (not exact peers). TTM = last four reported quarters, consolidated, from the stores at build time.
DATA = os.environ.get("DATA_DIR", "/home/claude/fingod-company-data") + "/pages/"
MCAP = json.load(open(R + "mcap/mcap.json"))
def peer(isin, why):
    q = None; nm = MCAP.get(isin, {}).get("n", isin)
    try:
        pg = json.load(open(DATA + isin + ".json")); nm = pg["name"].replace(" Limited", "").replace(" Ltd", ""); q = [(x["q"], x["revenue"], x["ebitda"], x["pat"]) for x in pg["quarters"]][-4:]
    except Exception:
        rows = {}
        for l in open(R + "results_if/numbers.jsonl"):
            if isin not in l: continue
            r = json.loads(l)
            if r.get("cons") == "Consolidated" and (r["n"].get("ctx_days") or 0) < 100: rows[datetime.datetime.strptime(r["to"].title(), "%d-%b-%Y")] = r
        ks = sorted(rows)[-4:]; q = [(k.strftime("%b-%y"), rows[k]["n"]["inc"], rows[k]["n"]["ebitda"], rows[k]["n"]["pat"]) for k in ks]
        nm = {"INE541A01023": "GMM Pfaudler"}.get(isin, nm)
    inc = sum(x[1] for x in q); eb = sum(x[2] for x in q); pat = sum(x[3] for x in q); m = MCAP[isin]["m"]
    return dict(name=nm, why=why, m=m, inc=inc, opm=eb / inc * 100, npm=pat / inc * 100, pe=(m / pat if pat > 0 else None), per=f"{q[0][0]} to {q[-1][0]}")
PEERS = [peer("INE541A01023", "Glass-lined reactors, mixing and process equipment for pharma and chemicals. Named by Tipco as a competitor."),
         peer("INE461D01028", "Glass-lined equipment, filtration, drying and heat transfer for chemical and pharma plants."),
         peer("INE074A01025", "Process plants for bioenergy, ethanol and biogas. Named by Tipco as a competitor.")]
ME = dict(name="Tipco", m=MC["m"], inc=TTM_INC, opm=TTM_OPM, npm=TTM_NPM, pe=PE_TTM, per="H2 FY26 and H1 FY27")
def prow(d, me=False):
    pe = "loss" if d["pe"] is None else f"{d['pe']:.0f}x"
    return f'<tr class="{"me" if me else ""}"><th scope="row">{e(d["name"])}<br><small>{e(d["per"])}</small></th><td>{d["m"]:,.0f}</td><td>{d["inc"]:,.0f}</td><td>{d["opm"]:.1f}%</td><td>{d["npm"]:.1f}%</td><td>{pe}</td></tr>'
PEERH = prow(ME, True) + "".join(prow(d) for d in PEERS)
PEERW = "".join(f"<li><b>{e(d['name'])}</b> {e(d['why'])}</li>" for d in PEERS)

# ---- key measures: six topics, each a plain factual line from the filings. No grades, no score, no overall label.
yoy_inc = g(c["inc"], y["inc"]); yoy_pat = g(c["pat"], y["pat"])
CHK = [
    ("Growth", f"Income {pc(yoy_inc)}, profit {pc(yoy_pat)} on H1 FY26."),
    ("Profitability", f"EBITDA margin {TTM_OPM:.1f}% (TTM), ROCE {ROCE:.0f}% in FY26."),
    ("Balance sheet", f"Debt to equity {DE:.2f}, current ratio {CURR:.2f}; borrowings ₹41 Cr to ₹10.6 Cr in six months."),
    ("Cash conversion", f"Cash from operations was {OCF_PAT:.0f}% of profit in H1 FY27."),
    ("Governance", "On BSE surveillance (Stage I); auditor remarks on director-linked loans and rent; promoter-group transactions; a director, the CFO and the auditor left within five months."),
    ("Track record", "Listed 1 Apr 2026: one annual report, two results, two calls. Claims due in 2027 and later cannot be checked yet."),
]
CHKH = "".join(f'<div class="ck"><b>{a}</b><p>{e(t)}</p></div>' for a, t in CHK)
PROS = [f"Income {pc(yoy_inc)} and profit {pc(yoy_pat)} on H1 FY26; EBITDA margin {c['opm']:.1f}% against {y['opm']:.1f}% a year earlier.",
        f"Debt to equity down from 1.13 to {DE:.2f}; borrowings ₹41 Cr to ₹10.6 Cr by 30 Sep; IPO money used for debt repayment, as stated.",
        f"ROCE {ROCE:.0f}% and ROE {ROE:.0f}% in FY26; order book up from ₹76 Cr at March to “more than ₹100 Cr” for Tipco alone, by management's account.",
        "New lines beyond paints: cosmetics and pharma mixing under a German partnership, defence dispersion with DRDO, exports up from 2.6% to 7.1% of revenue.",
        f"On the last two halves it trades at {PE_TTM:.0f}x profit, against {min(d['pe'] for d in PEERS if d['pe']):.0f}x to {max(d['pe'] for d in PEERS if d['pe']):.0f}x for the three nearest listed names (which earn {min(d['opm'] for d in PEERS):.0f}–{max(d['opm'] for d in PEERS):.0f}% EBITDA margins, against {TTM_OPM:.0f}%)."]
CONS = ["BSE has had it on enhanced surveillance (Stage I) since 24 Apr 2026; the auditor's report flags interest-free director-linked loans and non-arm's-length rent.",
        f"Profit is not turning into cash: ₹8.3 Cr from operations against ₹16.5 Cr profit in H1 FY27 (receivables fell ₹67 Cr to ₹48 Cr, which should help).",
        "Promoter-group dealings are large: ₹18.7 Cr property sale to the Chairman and co-promoter, purchases from Hanutech, and the Ranks and Hanutech acquisitions paid from a ₹169 Cr preferential issue (about 59.9 lakh new shares and warrants).",
        "Half-year income swings (₹50 Cr, ₹96 Cr, ₹74 Cr), customer concentration (top ten clients 67% of revenue) and a plan that changed between June and November (new Pune plant became a leased shed plus Satara land).",
        "Management's long-term targets (₹300 Cr run rate in FY28, ₹100–150 Cr profit by FY29) are far from today's ₹33 Cr TTM profit; no filed number checks them yet."]
WATCH = ["Operating cash flow in the FY27 annual report against reported profit.", "Whether the Ranks and Hanutech acquisitions close on the stated terms and what they add to income.", "The ₹9 Cr semiconductor and defence order book becoming 4–5x by about March 2027.", "BSE surveillance status at the next review, and the new auditor's first report."]
TAKE = (f"In H1 FY27, income rose {yoy_inc:.0f}% and net profit {yoy_pat:.0f}% on the same half a year earlier, EBITDA margin reached {c['opm']:.1f}%, and borrowings fell from ₹41 Cr to ₹10.6 Cr. "
        f"Set against that: cash from operations was {OCF_PAT:.0f}% of profit, the stock is on BSE surveillance (Stage I), the auditor flagged director-linked loans and rent, and the company has one annual report and two results since listing. "
        f"The next filings that settle these points are the FY27 annual report (cash flow, related-party notes), the closing of the Ranks and Hanutech acquisitions, and the order-book update due around March 2027.")
LI = lambda L: "".join(f"<li>{e(x)}</li>" for x in L)

PAGE = f"""<title>Tipco Engineering profile</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&family=Fraunces:opsz,wght@9..144,600&display=swap">
<style>
/* layout: one reading column; what it is, what it earned, what the stock did, what was promised, what to watch */
:root{{--bg:#f3f4f2;--panel:#ffffff;--ink:#1c2326;--mut:#667276;--line:#dde1de;--bar:#c9d1cf;--acc:#0f6b6e;--c1:#2f6f9f;--c2:#0f6b6e;--c3:#b8731a;--up:#17794a;--dn:#b3352d;--warn:#a7791a;--warnbg:#f6ecd3;
--fd:'Fraunces',Georgia,serif;--fb:'IBM Plex Sans',system-ui,sans-serif;--fm:'IBM Plex Mono',ui-monospace,monospace}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#111718;--panel:#192123;--ink:#e6ecea;--mut:#92a0a3;--line:#2a3538;--bar:#37464a;--acc:#4cc2c4;--c1:#6fb0e0;--c2:#4cc2c4;--c3:#e0a350;--up:#4cc58a;--dn:#ef7b72;--warn:#e0b653;--warnbg:#2f2a17;color-scheme:dark}}}}
:root[data-theme="dark"]{{--bg:#111718;--panel:#192123;--ink:#e6ecea;--mut:#92a0a3;--line:#2a3538;--bar:#37464a;--acc:#4cc2c4;--c1:#6fb0e0;--c2:#4cc2c4;--c3:#e0a350;--up:#4cc58a;--dn:#ef7b72;--warn:#e0b653;--warnbg:#2f2a17;color-scheme:dark}}
body{{background:var(--bg);color:var(--ink);font:15px/1.5 var(--fb);padding-block:20px 40px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}}
main{{max-width:780px;margin:0 auto;display:grid;gap:18px;grid-template-columns:minmax(0,1fr)}} main>*{{min-width:0}}
h1{{font:600 28px/1.15 var(--fd);margin:0;text-wrap:balance}} h2{{font:600 12px/1 var(--fb);letter-spacing:.09em;text-transform:uppercase;color:var(--mut);margin:0 0 12px}}
.mut,small{{color:var(--mut)}} .up{{color:var(--up)}} .dn{{color:var(--dn)}}
section,header{{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:18px}}
header{{display:grid;gap:14px}} .top{{display:flex;justify-content:space-between;gap:14px;align-items:flex-start;flex-wrap:wrap}}
.sub{{color:var(--mut);font:13px var(--fm);margin-top:6px;overflow-wrap:anywhere}}
.px{{text-align:right}} .px b{{font:600 26px var(--fd);display:block}} .px small{{font-size:12px}}
.chips{{display:flex;gap:8px;flex-wrap:wrap;font-size:13px}} .chips span{{border:1px solid var(--line);border-radius:6px;padding:3px 9px}} .chips .warn{{background:var(--warnbg);color:var(--warn);border-color:transparent;font-weight:600}}
.lede{{margin:0}}
.scroll{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:14px}}
th,td{{padding:9px 5px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}} table{{font-size:13px}} tbody th{{min-width:0;padding-right:2px}} thead th{{font:500 11px var(--fm);color:var(--mut)}} tbody th{{text-align:left;font-weight:500;white-space:normal}}
tbody tr:last-child th,tbody tr:last-child td{{border-bottom:0}}
table.txt{{min-width:640px}} table.txt td,table.txt th{{white-space:normal;text-align:left;vertical-align:top;font-size:13.5px}} table.txt thead th{{white-space:nowrap}}
.note{{font-size:12.5px;color:var(--mut);margin:10px 0 0}}
.charts{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin-top:14px}} figure{{margin:0;min-width:0}} figcaption{{font:500 13px var(--fb);margin-bottom:2px}}
svg{{width:100%;height:auto;display:block}} .bv{{font:500 10.5px var(--fm);fill:var(--mut)}} .bl{{fill:var(--ink)}} .bx{{font:400 9.5px var(--fm);fill:var(--mut)}}
.gl{{stroke:var(--line);stroke-width:1}} .ax{{font:400 11px var(--fm);fill:var(--mut)}} .ln{{fill:none;stroke:var(--acc);stroke-width:2;stroke-linejoin:round}} .ev{{stroke:var(--c3);stroke-width:1;stroke-dasharray:3 3}} .evd{{fill:var(--c3)}} .endd{{fill:var(--acc)}} .bl2{{font:600 12px var(--fm);fill:var(--ink)}}
dl{{margin:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:14px}} dt{{font-size:12px;color:var(--mut)}} dd{{margin:2px 0 0;font-weight:500}} dd small{{display:block;font-weight:400;font-size:12px}}
dl.long{{grid-template-columns:1fr;gap:0}} dl.long>div{{padding:12px 0;border-bottom:1px solid var(--line)}} dl.long>div:last-child{{border-bottom:0}} dl.long dd{{font-weight:400}}
ul{{margin:0;padding-left:18px;display:grid;gap:6px}} ul.due{{list-style:none;padding:0;gap:0}} ul.due li{{display:grid;gap:2px;padding:10px 0;border-bottom:1px solid var(--line)}} ul.due li:last-child{{border-bottom:0}} ul.due em{{font-style:normal;font-size:12.5px;color:var(--mut)}}
.two{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:20px}}
a{{color:var(--acc)}} .tn{{padding:12px 0;border-bottom:1px solid var(--line);display:grid;gap:6px}} .tn h3{{margin:0;font:600 15px var(--fb)}} .tn p{{margin:0;font-size:14px;display:grid;grid-template-columns:78px 1fr;gap:8px}} .tn p b{{font:500 11px var(--fm);text-transform:uppercase;letter-spacing:.05em;color:var(--mut);padding-top:3px}} .tn .rec{{color:var(--ink);background:var(--bg);border-radius:6px;padding:6px 8px;grid-template-columns:70px 1fr}} footer{{font-size:12px;color:var(--mut);display:grid;gap:4px;padding:4px 2px}}

.rts{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}} .rt{{display:grid;gap:1px;background:var(--bg);border-radius:8px;padding:9px 11px}} .rt span{{font-size:11.5px;color:var(--mut)}} .rt b{{font:600 17px var(--fd)}} .rt small{{font-size:11.5px}}
tr.me th,tr.me td{{background:var(--bg);font-weight:600}}
.ck{{display:grid;display:block;padding:10px 0;border-bottom:1px solid var(--line)}} .ck p{{margin:2px 0 0;font-size:13.5px;color:var(--mut)}} .tag{{height:fit-content;text-align:center;border-radius:6px;padding:3px 0;font:600 12px var(--fm)}} .tag.strong{{background:color-mix(in srgb,var(--up) 18%,transparent);color:var(--up)}} .tag.fair{{background:var(--warnbg);color:var(--warn)}} .tag.weak{{background:color-mix(in srgb,var(--dn) 16%,transparent);color:var(--dn)}}
.over{{font:600 19px/1.25 var(--fd);margin:0 0 4px}} .pc{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:20px;margin-top:16px}} .pc h3{{margin:0 0 8px;font:600 14px var(--fb)}}
@media (max-width:480px){{h1{{font-size:24px}} .px{{text-align:left}}}}
</style>
<main>
<header>
 <div class="top"><div><h1>{e(NAME)}</h1><div class="sub">BSE SME · {CODE} · {ISIN} · listed 1 Apr 2026</div></div>
 <div class="px"><b>₹{PX:,.0f}</b><small>close {DL(PXD)} · market cap ₹{MC['m']:,.0f} Cr</small></div></div>
 <div class="chips">{f'<span class="warn">BSE surveillance: ESM Stage I</span>' if ESM_ROW else ''}<span>Half-yearly filer</span><span>2 concalls · 1 annual report · 2 presentations read</span></div>
 <p class="lede">{e(BIZ['description'])} Customers are mostly paint, cement and construction-chemical makers; new lines are cosmetics and pharma mixing under a German partnership, and defence dispersion work with DRDO.</p>
 <div class="rts">{RATH}</div>
 <dl>{FACTH}</dl>
 <small class="mut">Data as of: price {DL(PXD)} {PXD[:4]} close · results to 30 Sep 2026 · page built {BUILT:%d %b %Y, %H:%M} IST. Prices and ratios recompute on every rebuild; the page does not update itself.</small>
</header>

<section><h2>Results · H1 FY27 · ₹ Crore</h2>
 <div class="scroll"><table><thead><tr><th></th><th>H1 27</th><th>H2 26</th><th>H1 26</th><th>HoH</th><th>YoY</th></tr></thead><tbody>{FTAB}</tbody></table></div>
 <div class="charts">{CHARTS}</div>
 <p class="note">Figures are the company's own presentation numbers (total income, EBITDA, net profit). H1 FY26 is FY26 less H2 FY26. FY26 full year: income ₹146 Cr, EBITDA ₹38.9 Cr (26.6%), net profit ₹25.3 Cr, diluted EPS ₹16.44. Income is total income, margin is EBITDA margin, profit is net profit. As a half-yearly filer it gets no quarterly verdict; HoH compares with the previous half.</p></section>

<section><h2>Why margins rose, and where the cash went</h2>
 <dl>{CASHH}</dl>
 <p class="note" style="margin-top:14px">Material cost fell from 75.2% of income in FY25 to 64.6% in FY26 and 57.9% in H1 FY27 (28 Nov call). Profit of ₹16.5 Cr against operating cash flow of ₹8.3 Cr in the same half is the number to watch as receivables are collected.</p>
 <p class="note">Valuation arithmetic: market cap ₹{MC['m']:,.0f} Cr ÷ net profit of the last two halves (₹{ttm:.1f} Cr) = {PE_TTM:.0f}x; ÷ FY26 net profit = {PE_FY:.0f}x. Before the shares and warrants from the preferential issue. Not a view on value.</p></section>

<section><h2>The stock since listing</h2>
 {PXSVG}
 <p class="note">Closing price on BSE, 1 Apr to {DL(PXD)} {PXD[:4]}. Low ₹{LO[3]:,.0f} ({DL(LO[0])}), high ₹{HI[2]:,.0f} ({DL(HI[0])}). Dashed lines mark the two result filings. About {PX / FIRST[1]:.1f}x the first-day close of ₹{FIRST[1]:,.0f}.</p>
 <div class="scroll" style="margin-top:12px"><table><thead><tr><th></th><th>Before</th><th>+1d</th><th>+5d</th><th>+20d</th></tr></thead><tbody>{REACT}</tbody></table></div>
 <p class="note">Absolute moves with no market benchmark, since this stock has no index series here. The last 20 trading days to {DL(PXD)} were +{(ser[-1][1] / ser[-21][1] - 1) * 100:.0f}%.</p></section>

<section><h2>What it makes and who buys it</h2>
 <div class="two"><div><ul>{PRODH}</ul></div><div><div class="scroll"><table><thead><tr><th></th><th>Then</th><th>Now</th></tr></thead><tbody>{MIXH}</tbody></table></div>
 <p class="note">Customers named: {e(CUST)}. Priced at about 60% of comparable European equipment (management), above domestic peers. Competitors named by the company: NETZSCH, Bühler, WAB, GMM Pfaudler, Tetra Pak, VIB; domestic Raj Process, Praj.</p></div></div></section>

<section><h2>Nearest listed names (not like-for-like)</h2>
 <div class="scroll"><table><thead><tr><th></th><th>Mcap ₹Cr</th><th>TTM inc</th><th>EBITDA</th><th>Net</th><th>P/E</th></tr></thead><tbody>{PEERH}</tbody></table></div>
 <ul style="margin-top:12px">{PEERW}</ul>
 <p class="note">No listed company makes the same bead mills, dispersers and mixers for paints at this size; these are the closest listed process-equipment makers and two of them are named by Tipco itself. They are {min(d['m'] for d in PEERS)/MC['m']:.0f}–{max(d['m'] for d in PEERS)/MC['m']:.0f}x Tipco in market cap and {min(d['inc'] for d in PEERS)/TTM_INC:.0f}–{max(d['inc'] for d in PEERS)/TTM_INC:.0f}x in income, run on much lower margins and carry different mixes, so read the margin and P/E gaps as a spread, not as a discount or premium. TTM is the last four reported quarters (consolidated) for peers, last two halves for Tipco, from the stores at build time. P/E is market cap divided by TTM net profit. Where a peer's latest quarter is not yet in the store, its window ends earlier.</p></section>

<section><h2>Said in June, said in November</h2>
 <div class="tnl">{TN}</div>
 <h2 style="margin-top:22px">Claims that fall due</h2><ul class="due">{DUEH}</ul>
 <p class="note">Statements are the company's own, taken from the call transcripts and the annual report. Nothing here is checked against a later filing yet.</p></section>

<section><h2>Read this before anything else</h2><dl class="long">{GOVH}</dl>
 <p class="note">From the annual report FY26 (auditor's report, directors' report, related-party note), the 28 Nov call, and the BSE surveillance lists.</p></section>

<section><h2>Final takeaway</h2>
 <p class="over" style="font-size:16px;line-height:1.5;font-weight:500">{e(TAKE)}</p>
 <p class="note" style="margin:6px 0 10px">A summary of the facts on this page, not a buy or sell view. The six measures below are taken straight from the filings and recomputed on every build; no grade or score is given.</p>
 {CHKH}
 <div class="pc"><div><h3>Positives in the filings</h3><ul>{LI(PROS)}</ul></div><div><h3>Concerns in the filings</h3><ul>{LI(CONS)}</ul></div></div>
 <h3 style="margin:18px 0 8px;font:600 14px var(--fb)">What to watch next</h3><ul>{LI(WATCH)}</ul>
 <p class="note">Every line comes from the annual report, the calls, the presentations or the price files shown on this page. Management claims are labelled as theirs.</p></section>

<footer><span>Sources: annual report FY26 (read in full, 9 chunks), concalls 3 Jun and 28 Nov 2026, presentations 20 Jun and 27 Nov 2026, BSE price files, BSE surveillance lists.</span><span>For educational purpose only. Not an investment advice.</span><span>FinGod research desk · prototype page, machine-read sources; check figures against the filings.</span></footer>
</main>
"""
open(OUT, "w").write(PAGE); print("wrote", OUT, len(PAGE))
