"""Company profile page (HTML) from a fingod-company-data page. Prototype, 29 Nov 2026.
usage: python3 scripts/company_page_html.py ISIN OUT.html [DATA_DIR=/home/claude/fingod-company-data]
Reads DATA_DIR/pages/<ISIN>.json and DATA_DIR/claims/<ISIN>.json. One self-contained page: no libraries, inline SVG, light and dark."""
import sys, json, os, html

ISIN = sys.argv[1]; OUT = sys.argv[2]; DATA = sys.argv[3] if len(sys.argv) > 3 else "/home/claude/fingod-company-data"
P = json.load(open(f"{DATA}/pages/{ISIN}.json"))
try: CL = json.load(open(f"{DATA}/claims/{ISIN}.json")).get("claims", [])
except Exception: CL = []
e = lambda s: html.escape(str(s if s is not None else ""))
Q = P["quarters"]
def g(a, b): return None if a is None or b in (None, 0) or b <= 0 else (a / b - 1) * 100
def n0(v): return "-" if v is None else f"{v:,.0f}"
def pc(v): return "-" if v is None else f"{v:+,.0f}%"
def cls(v): return "" if v is None else ("up" if v > 0 else "dn" if v < 0 else "")
def opm(q): return None if q.get("ebitda") is None or not q.get("revenue") else q["ebitda"] / q["revenue"] * 100

cur = Q[-1]; prev = Q[-2] if len(Q) > 1 else None; yago = Q[-5] if len(Q) > 4 else None
VER = cur.get("verdict"); TAGS = cur.get("tags") or {}; NOTES = cur.get("verdict_notes") or []
BG = P.get("business_group") or {}; AR = P.get("annual_report") or {}; C = P.get("completeness") or {}

# --- latest quarter table (same five columns as the result card)
rows = []
def row(label, key, fmt=n0):
    c, p_, y = cur.get(key), (prev or {}).get(key), (yago or {}).get(key)
    qq, yy = g(c, p_), g(c, y)
    rows.append(f'<tr><th scope="row">{label}</th><td>{fmt(c)}</td><td>{fmt(p_)}</td><td>{fmt(y)}</td><td class="{cls(qq)}">{pc(qq)}</td><td class="{cls(yy)}">{pc(yy)}</td></tr>')
row("Sales", "revenue"); row("Operating profit", "ebitda")
mo = lambda q: None if not q else opm(q)
def pts(a, b): return "-" if a is None or b is None else f"{a - b:+.1f} pts"
rows.append(f'<tr><th scope="row">OPM %</th><td>{"-" if mo(cur) is None else f"{mo(cur):.1f}"}</td><td>{"-" if mo(prev) is None else f"{mo(prev):.1f}"}</td><td>{"-" if mo(yago) is None else f"{mo(yago):.1f}"}</td><td>{pts(mo(cur), mo(prev))}</td><td>{pts(mo(cur), mo(yago))}</td></tr>')
row("Net profit (PAT)", "pat")
TABLE = "".join(rows)

# --- six-quarter bars (each series on its own scale, whole numbers)
def bars(key, title, color):
    vals = [q.get(key) for q in Q]; mx = max([v for v in vals if v is not None and v > 0] or [1])
    W, H, pad, base = 320, 118, 8, 92; bw = (W - 2 * pad) / len(Q); out = []
    for i, (q, v) in enumerate(zip(Q, vals)):
        x = pad + i * bw + bw * 0.14; w = bw * 0.72
        h = 0 if v is None or v <= 0 else max(2, (v / mx) * 62)
        last = i == len(Q) - 1
        out.append(f'<rect x="{x:.1f}" y="{base - h:.1f}" width="{w:.1f}" height="{h:.1f}" rx="2" fill="{color if last else "var(--bar)"}"/>')
        out.append(f'<text x="{x + w / 2:.1f}" y="{base - h - 5:.1f}" text-anchor="middle" class="bv{" bl" if last else ""}">{n0(v)}</text>')
        out.append(f'<text x="{x + w / 2:.1f}" y="{base + 15}" text-anchor="middle" class="bx">{e(q["q"][:3])}</text><text x="{x + w / 2:.1f}" y="{base + 26}" text-anchor="middle" class="bx">{e(q["q"][4:])}</text>')
    return f'<figure><figcaption>{title}</figcaption><svg viewBox="0 0 {W} {H + 18}" role="img" aria-label="{title}, last six quarters">{"".join(out)}</svg></figure>'
CHARTS = bars("revenue", "Sales", "var(--c1)") + bars("ebitda", "Operating profit", "var(--c2)") + bars("pat", "Net profit", "var(--c3)")

# --- verdict history
def vchip(v): return f'<span class="chip t-{(v or "na").lower()}">{e(v or "n/a")}</span>'
HIST = "".join(f'<li><span>{e(q["q"])}</span>{vchip(q.get("verdict"))}</li>' for q in Q[-4:])
tg = lambda k, d: e(TAGS.get(k) or d)

# --- business and annual report
def li(items, f=lambda x: e(x)): return "".join(f"<li>{f(x)}</li>" for x in items) or "<li class=\"mut\">Not stated in the report</li>"
CAPEX = li(AR.get("capex_or_capacity", AR.get("capacity_or_capex", [])), lambda x: f'{e(x.get("item"))}: ₹{x["amount_cr"]:,.1f} Cr <span class="mut">({e(x.get("timeline"))})</span>' if x.get("amount_cr") is not None else e(x.get("item")))
RISKS = li(AR.get("key_risks", []))
AUD = AR.get("auditor") or {}
def kv(k, v): return f'<div><dt>{k}</dt><dd>{v}</dd></div>'
FACTS = "".join([kv("Auditor opinion", e((AUD.get("opinion") or "-").capitalize())), kv("Order book", "-" if AR.get("order_book_cr") is None else f'₹{AR["order_book_cr"]:,.0f} Cr'),
                 kv("Promoter holding", "-" if AR.get("promoter_holding_pct") is None else f'{AR["promoter_holding_pct"]:.1f}%'), kv("Employees", n0(AR.get("employees"))), kv("Dividend per share", "-" if AR.get("dividend_per_share") is None else f'₹{AR["dividend_per_share"]}')])

# --- peers
PEERS = "".join(f"<li>{e(x['name'].replace(' Limited','').replace(' Ltd',''))}</li>" for x in BG.get("peers") or []) or '<li class="mut">No true peers found yet</li>'
peer_note = {"sub-group": "Same sub-group", "group": "Same broad group, no close sub-group"}.get(BG.get("peer_basis"), "")

# --- claims
def claim(c):
    pr = c.get("price_at_claim") or {}
    d20 = pr.get("d20_vs_mkt"); d120 = pr.get("d120_vs_mkt")
    src = (c.get("sources") or [{}])[0]
    link = f'<a href="{e(src.get("url"))}" target="_blank" rel="noopener">{e(src.get("source", "source").replace("_", " "))}</a>' if src.get("url") else e(src.get("source", ""))
    px = "" if d20 is None else f'<span class="px">Stock vs market: <b class="{cls(d20)}">{pc(d20)}</b> after 20 days{"" if d120 is None else f", <b class=\"" + cls(d120) + "\">" + pc(d120) + "</b> after 120"}</span>'
    return f'<li><span class="cat">{e(c.get("cat"))}</span><span class="st">{e(c.get("statement"))}</span><span class="meta">{e(c.get("period"))} · {link}</span>{px}</li>'
CLAIMS = "".join(claim(c) for c in CL[:6]) or '<li class="mut">No management claims captured yet</li>'
missing = ", ".join(m["q"] for m in C.get("missing", [])) or "none"
mc = P.get("mcap_cr")

PAGE = f"""<title>{e(P['name'].replace(' Limited','').replace(' Ltd',''))} profile</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&family=Fraunces:opsz,wght@9..144,600&display=swap">
<style>
/* layout: one reading column, result-card table first, evidence below; ledger paper feel with a slate-teal accent */
:root{{--bg:#f3f4f2;--panel:#ffffff;--ink:#1c2326;--mut:#667276;--line:#dde1de;--bar:#c9d1cf;--acc:#0f6b6e;--c1:#2f6f9f;--c2:#0f6b6e;--c3:#b8731a;--up:#17794a;--dn:#b3352d;
--t-blockbuster:#0b5e3a;--t-excellent:#2f8a4f;--t-strong:#4f8f2e;--t-steady:#a7791a;--t-weak:#c4682a;--t-poor:#b3352d;--t-na:#7a8588;
--fd:'Fraunces',Georgia,serif;--fb:'IBM Plex Sans',system-ui,sans-serif;--fm:'IBM Plex Mono',ui-monospace,monospace}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#111718;--panel:#192123;--ink:#e6ecea;--mut:#92a0a3;--line:#2a3538;--bar:#37464a;--acc:#4cc2c4;--c1:#6fb0e0;--c2:#4cc2c4;--c3:#e0a350;--up:#4cc58a;--dn:#ef7b72;color-scheme:dark}}}}
:root[data-theme="dark"]{{--bg:#111718;--panel:#192123;--ink:#e6ecea;--mut:#92a0a3;--line:#2a3538;--bar:#37464a;--acc:#4cc2c4;--c1:#6fb0e0;--c2:#4cc2c4;--c3:#e0a350;--up:#4cc58a;--dn:#ef7b72;color-scheme:dark}}
body{{background:var(--bg);color:var(--ink);font:15px/1.5 var(--fb);padding-block:20px 40px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}}
main{{max-width:760px;margin:0 auto;display:grid;gap:18px;grid-template-columns:minmax(0,1fr)}} main>*{{min-width:0}}
h1{{font:600 28px/1.15 var(--fd);margin:0;text-wrap:balance}} h2{{font:600 12px/1 var(--fb);letter-spacing:.09em;text-transform:uppercase;color:var(--mut);margin:0 0 12px}}
.mut{{color:var(--mut)}} .up{{color:var(--up)}} .dn{{color:var(--dn)}}
section,header{{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:18px}}
header{{display:grid;gap:14px}} .top{{display:flex;justify-content:space-between;gap:14px;align-items:flex-start;flex-wrap:wrap}}
.sub{{color:var(--mut);font:13px var(--fm);margin-top:6px;overflow-wrap:anywhere}}
.verdict{{display:grid;gap:6px;justify-items:end;text-align:right}} .verdict small{{color:var(--mut);font-size:12px}}
.chip{{display:inline-block;padding:4px 12px;border-radius:6px;color:#fff;font-weight:600;font-size:14px;background:var(--t-na)}}
.t-blockbuster{{background:var(--t-blockbuster)}}.t-excellent{{background:var(--t-excellent)}}.t-strong{{background:var(--t-strong)}}.t-steady{{background:var(--t-steady)}}.t-weak{{background:var(--t-weak)}}.t-poor{{background:var(--t-poor)}}
.tags{{display:flex;gap:8px;flex-wrap:wrap;font-size:13px}} .tags span{{border:1px solid var(--line);border-radius:6px;padding:3px 9px}} .tags b{{font-weight:600}}
.biz{{margin:0;font-size:15px}} .grp{{font-size:13px;color:var(--mut)}}
.scroll{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:14px;min-width:420px}}
th,td{{padding:9px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}} thead th{{font:500 12px var(--fm);color:var(--mut)}} tbody th{{text-align:left;font-weight:500;white-space:normal}}
tbody tr:last-child th,tbody tr:last-child td{{border-bottom:0}} td:nth-child(5),td:nth-child(6){{font-weight:600}}
.note{{font-size:12px;color:var(--mut);margin:10px 0 0}}
.charts{{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:14px}} figure{{margin:0;min-width:0}} figcaption{{font:500 13px var(--fb);margin-bottom:2px}}
svg{{width:100%;height:auto;display:block}} .bv{{font:500 10.5px var(--fm);fill:var(--mut)}} .bl{{fill:var(--ink);font-weight:500}} .bx{{font:400 9px var(--fm);fill:var(--mut)}}
.two{{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:18px}} .two>div{{min-width:0}}
ul{{margin:0;padding-left:18px;display:grid;gap:5px}} ul.plain{{list-style:none;padding:0}}
.hist{{display:flex;gap:8px;flex-wrap:wrap;list-style:none;padding:0}} .hist li{{display:grid;gap:4px;justify-items:start}} .hist span:first-child{{font:12px var(--fm);color:var(--mut)}}
dl{{margin:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px}} dt{{font-size:12px;color:var(--mut)}} dd{{margin:2px 0 0;font-weight:500}}
.claims li{{list-style:none;display:grid;gap:3px;padding:10px 0;border-bottom:1px solid var(--line)}} .claims li:last-child{{border-bottom:0}} .claims{{padding:0}}
.cat{{font:500 11px var(--fm);text-transform:uppercase;letter-spacing:.06em;color:var(--acc)}} .st{{font-weight:500}} .meta,.px{{font-size:12.5px;color:var(--mut)}} .px b{{font-weight:600}}
a{{color:var(--acc)}} footer{{font-size:12px;color:var(--mut);display:grid;gap:4px;padding:4px 2px}}
@media (max-width:480px){{h1{{font-size:24px}} .verdict{{justify-items:start;text-align:left}}}}
</style>
<main>
<header>
 <div class="top"><div><h1>{e(P['name'])}</h1><div class="sub">{e(P['sym'])} · BSE {e(P.get('scrip'))} · {e(ISIN)}{"" if not mc else f" · market cap ₹{mc:,.0f} Cr"}</div></div>
 <div class="verdict">{vchip(VER)}<small>Quarterly Verdict {e(cur.get('verdict_version') or '')} · {e(cur['q'])} results</small></div></div>
 <div class="tags"><span>Versus expectation: <b>{tg('vs_expectation','n/a')}</b></span><span>Momentum: <b>{tg('momentum','n/a')}</b></span>{"".join(f"<span>{e(n)}</span>" for n in NOTES)}</div>
 <p class="biz">{e(AR.get('business') or 'Business description not read yet.')}</p>
 <div class="grp">{"Business group: " + e(BG.get("subgroup_name") or BG.get("group_name")) if BG else "Business group: not assigned yet (annual report not read)"}</div>
</header>
<section><h2>Latest quarter · {e(cur['q'])} · ₹ Crore</h2>
 <div class="scroll"><table><thead><tr><th></th><th>{e(cur['q'])}</th><th>{e(prev['q']) if prev else ''}</th><th>{e(yago['q']) if yago else 'Year ago'}</th><th>QoQ</th><th>YoY</th></tr></thead><tbody>{TABLE}</tbody></table></div>
 <p class="note">Standalone/consolidated as held in the results store. Whole numbers.</p></section>
<section><h2>Last six quarters · ₹ Crore</h2><div class="charts">{CHARTS}</div></section>
<section><h2>Verdict history</h2><ul class="hist">{HIST}</ul><p class="note">Verdict compares each quarter with the one before and the same quarter last year. Tags never change the tier. A quarter shows n/a when the year-ago base is not held.</p></section>
<section><h2>Business and annual report · FY{e(AR.get('fy'))}</h2><div class="two"><div><h2>Capex and capacity</h2><ul>{CAPEX}</ul></div><div><h2>Key risks</h2><ul>{RISKS}</ul></div></div><dl style="margin-top:18px">{FACTS}</dl></section>
<section><h2>True business peers</h2><p class="note" style="margin:0 0 10px">{e(peer_note)}: {e(BG.get("subgroup_name") or "")}. Grouped by what the company makes, read from annual reports (machine-grouped, version 0).</p><ul class="plain" style="display:flex;flex-wrap:wrap;gap:6px 18px">{PEERS}</ul></section>
<section><h2>What management said, and what the stock did</h2><ul class="claims">{CLAIMS}</ul><p class="note">Stock vs market is the move after the claim date, relative to the market. It is context, not a prediction.</p></section>
<footer><span>Data held: {e(", ".join(C.get("held", [])))}. Missing: {e(missing)}. Concalls read: {e(C.get("concalls_read", 0))} of {e(C.get("concalls_found", 0))} found.</span><span>For educational purpose only. Not an investment advice.</span><span>FinGod research desk · built from public NSE and BSE filings · prototype page</span></footer>
</main>
"""
open(OUT, "w").write(PAGE); print("wrote", OUT, len(PAGE))
