"""DRY RUN ONLY (never sends): half-yearly result card for BSE-SME companies, read from the filing PDF.
Columns are: current half-year | preceding half-year | same half-year last year. Labels are half-year ends only (Mar / Sep).
Env: CODES (BSE scrip codes), FROM (YYYY-MM-DD, default 2025-10-01), GEMINI_API_KEY."""
import os, sys, tempfile, time, requests
from datetime import datetime
sys.path.insert(0, os.path.dirname(__file__))
from ci_out import p, publish
import gemini_read as gr, pdf_card as pc, results_fetcher as rf, card
HALF = """You are reading an Indian SME-listed company's HALF-YEARLY financial results filing (PDF, may be scanned).
Extract the 'Statement of Audited/Unaudited Financial Results' table. Return ONLY JSON:
{"unit":"lakh|crore|million|thousand|actual",
 "quarter_end_columns":["<current half-year end date>","<preceding half-year end date, or null if no such column is printed>","<same half-year end date last year>"],
 "column_headings":["<exact heading text printed above column c>","<heading above p, or null>","<heading above y>"],
 "consolidated": {"revenue":[c,p,y],"other_income":[c,p,y],"total_income":[c,p,y],"total_expenses":[c,p,y],"finance_costs":[c,p,y],"depreciation":[c,p,y],"exceptional_items":[c,p,y],"pbt":[c,p,y],"tax":[c,p,y],"pat":[c,p,y],"eps":[c,p,y]} or null,
 "standalone": {same keys} or null,
 "year_ended_column": {"end_date":"<date the full year ended>","consolidated":{"revenue":v,"other_income":v,"total_income":v,"total_expenses":v,"finance_costs":v,"depreciation":v,"exceptional_items":v,"pbt":v,"tax":v,"pat":v} or null,"standalone":{same keys} or null} or null}
Rules: c = the current HALF-YEAR column (six months), p = the immediately preceding half-year column, y = the same half-year one year earlier. If the filing shows 'Half year ended 30.09.2025 | Half year ended 31.03.2025 | Half year ended 30.09.2024', those are c, p, y.
Some filings print only two half-year columns (current half-year and the same half-year last year) plus a 'Year ended' (full year) column. Then p is NOT printed: use null for the p date and null for every p value, and put the full-year column's values in year_ended_column. Never put a full-year figure in p.
revenue = 'Revenue from operations' (total, incl. other operating income). exceptional_items = 'Exceptional items' as a signed number (a loss/expense printed in brackets is negative, a gain is positive; null if none). pbt = profit before tax (after exceptional items). pat = net profit/(loss) for the period (after tax).
Numbers exactly as printed, in the printed unit; negatives for losses. Use null for any value not present. Do not compute or guess."""

def sme_ok(d, i):
    """SME statements: total income - expenses must equal PBT; PAT must be sane versus PBT (tax lines often exclude deferred tax, so PBT - tax is NOT required to equal PAT)."""
    ti, ex, pbt, pat = (pc.val(d, x, i) for x in ("total_income", "total_expenses", "pbt", "pat"))
    if None in (ti, ex, pbt, pat): return False
    exc = pc.val(d, "exceptional_items", i) or 0          # exceptional items sit between operating profit and PBT
    tol = max(1.5, 0.002 * max(abs(ti), abs(ex)))
    # the sign of an exceptional item is often printed ambiguously (brackets): accept either sign, but only if the statement then adds up exactly
    if min(abs((ti - ex + exc) - pbt), abs((ti - ex - exc) - pbt)) > tol: return False
    if pbt > 0 and not (-0.3 * pbt <= pat <= 1.6 * pbt): return False      # PAT may exceed PBT on a deferred-tax credit
    if pbt <= 0 and pat > 0.5 * abs(pbt) + 1.5: return False
    return True

def read_half_card(content, key, name="", need_ebitda=True):
    """-> (dict(basis, q, quarters), 'ok') or (None, reason). Reads a half-yearly results PDF (SME). Columns: current half | preceding half | same half last year."""
    out, err = None, None
    if os.environ.get("HALF_NIM_ONLY") != "1":
        try:      # 15 Nov: rule reader first (no LLM, no quota, milliseconds on a text layer); every number still passes the strict arithmetic gate
            import rule_read as rr_
            os.environ.setdefault("RULE_OCR_ENGINE", "rapid")      # RapidOCR for the half-year statements only (tesseract garbles their ruled tables); quarterly reads keep their engine until the replay shows no regression
            rout, rwhy = rr_.read_pdf(content, "", None, allow_half=True)
            if rout is not None and rout.get("_half"):
                out = rout; p("  half-year read by the rule reader")
            else:
                p("  half-year rule reader:", str(rwhy)[:700])
        except Exception as e_:
            p("  half-year rule reader error:", repr(e_)[:80])
    if out is not None: pass
    elif os.environ.get("HALF_NIM_ONLY") == "1": out, err = None, "forced NVIDIA-only test"
    else: out, err = gr.read_pdf(key, pc.MODEL, content, tries=int(os.environ.get("PDF_TRIES", "3")), timeout=120, prompt=HALF)
    if out is None:
        # 15 Nov (Anondita): Gemini quota was exhausted for hours and the half-year card never posted. Fall back to the free NVIDIA text reader (every number it returns must appear in the filing text, then the same arithmetic gate below applies).
        try:
            import nim_read as nr_
            small = content
            try:      # only the statement pages go to the model: the whole filing made the free endpoint time out
                import fitz
                d_ = fitz.open(stream=content, filetype="pdf"); keep = []
                for i_, pg_ in enumerate(d_):
                    t_ = pg_.get_text("text").lower()
                    if ("total income" in t_ or "revenue from operations" in t_) and ("profit" in t_) and "cash flow" not in t_[:600]: keep.append(i_)
                if keep:
                    d2_ = fitz.open(); [d2_.insert_pdf(d_, from_page=i_, to_page=i_) for i_ in keep[:3]]; small = d2_.tobytes()
            except Exception:
                small = content
            out, err2 = nr_.read_pdf(small, prompt=HALF, timeout=120)
            if out is None and "not found in the filing text" in str(err2):
                # garbled text layer (digits mis-encoded): read the OCR text of the same pages instead; the same 'every number must be printed' guard applies
                try:
                    import rule_read as rr_
                    pages_ = rr_._pdf_rows(small, ocr=True); otxt = "\n".join(f"[PAGE {i_+1} TEXT]\n{t_}" for i_, (t_, _r) in enumerate(pages_))
                    orig_ = nr_.pdf_text; nr_.pdf_text = lambda b, limit=45000: otxt[:limit]
                    try: out, err2 = nr_.read_pdf(small, prompt=HALF, timeout=120)
                    finally: nr_.pdf_text = orig_
                except Exception as e2_:
                    err2 = f"{str(err2)[:120]} | ocr retry error {repr(e2_)[:60]}"
            if out is not None: p("  half-year read by the NVIDIA backup (Gemini unavailable)")
            else: err = f"{str(err)[:40]} | {str(err2)[:300]}"
        except Exception as e_:
            err = f"{str(err)[:50]} | nim error {repr(e_)[:40]}"
    if out is None: return None, "pdf read failed: " + str(err)[:380]
    k = pc.K.get(str(out.get("unit", "")).lower()); cols = out.get("quarter_end_columns") or []
    p("  columns read:", cols, out.get("column_headings"), "unit", out.get("unit"))
    qe = [pc.parse_qend(x) for x in cols[:3]]
    derived = False
    ye = out.get("year_ended_column") if isinstance(out.get("year_ended_column"), dict) else None
    if k and len(qe) >= 3 and qe[1] is None and qe[0] and qe[2] and ye:
        # no preceding half-year column is printed: it is the full year minus the first half of that year (the same-half-last-year column)
        qy = pc.parse_qend(ye.get("end_date"))
        m0, m2 = qe[0][0] * 12 + qe[0][1], qe[2][0] * 12 + qe[2][1]
        if qy and qy[0] * 12 + qy[1] == m0 - 6 and m2 == m0 - 12:
            qe[1] = (qy[0], qy[1]); derived = True
            for b_ in ("consolidated", "standalone"):
                d_, y_ = out.get(b_), ye.get(b_)
                if isinstance(d_, dict) and isinstance(y_, dict):
                    for kk in ("revenue", "other_income", "total_income", "total_expenses", "finance_costs", "depreciation", "exceptional_items", "pbt", "tax", "pat"):
                        v_, h_ = y_.get(kk), (d_.get(kk) or [None, None, None])[2] if isinstance(d_.get(kk), list) and len(d_.get(kk)) >= 3 else None
                        if kk == "exceptional_items": v_, h_ = (v_ or 0), (h_ or 0)      # none printed means zero
                        if isinstance(v_, (int, float)) and isinstance(h_, (int, float)):
                            if not isinstance(d_.get(kk), list) or len(d_[kk]) < 3: d_[kk] = [None, None, None]
                            d_[kk][1] = round(v_ - h_, 4)
                    if isinstance(d_.get("eps"), list) and len(d_["eps"]) >= 3: d_["eps"][1] = None
            p("  preceding half-year derived as full year minus the first half (no separate column printed)")
    if not k or len(qe) < 3 or None in qe: return None, "unit or columns unreadable"
    mon = [x[0] * 12 + x[1] for x in qe]
    swapped = (mon[0] - mon[1], mon[0] - mon[2]) == (12, 6)      # filing lists current | same half last year | preceding half (e.g. Aptus Pharma)
    if swapped:
        for b_ in ("consolidated", "standalone"):
            d_ = out.get(b_)
            if isinstance(d_, dict):
                for kk, vv in list(d_.items()):
                    if isinstance(vv, list) and len(vv) >= 3: vv[1], vv[2] = vv[2], vv[1]
        mon[1], mon[2] = mon[2], mon[1]
    if not (mon[0] - mon[1] == 6 and mon[0] - mon[2] == 12): return None, "not a half-yearly filing (columns are not 6 and 12 months apart)"
    if qe[0][1] not in (3, 9): return None, "half-year end month is not Mar/Sep"
    q = rf.qcode(qe[0][0], qe[0][1])
    cons = out.get("consolidated")
    has_cons = isinstance(cons, dict) and pc.val(cons, "revenue", 0) is not None and pc.val(cons, "pat", 0) is not None
    why = "no usable statement"
    for basis in (("consolidated", "standalone") if has_cons else ("standalone",)):
        d = out.get(basis)
        if not isinstance(d, dict) or pc.val(d, "revenue", 0) is None or pc.val(d, "pat", 0) is None: continue
        oks = [sme_ok(d, i) for i in range(3)]
        p(" ", name, basis, "arithmetic by column (current, previous, year-ago):", oks)
        if not oks[0]:
            why = f"{basis} current half-year figures failed arithmetic checks"; continue      # the current column must pass; a basis that fails is never shown
        empty = {"revenue": None, "ebitda": None, "pbt": None, "pat": None, "eps": None, "bank": False}
        cur, prev, yago = (pc.to_m(d, i, k) if oks[i] else dict(empty) for i in range(3))   # a comparison column that fails its own checks is left blank, never shown wrong
        if not (oks[1] or oks[2]):
            why = f"{basis} both comparison half-years failed arithmetic checks"; continue
        if cur["revenue"] and prev["revenue"] and cur["revenue"] > 0 and prev["revenue"] > 0 and (cur["revenue"] / prev["revenue"] > 50 or prev["revenue"] / cur["revenue"] > 50):
            why = f"{basis} figures inconsistent with the previous half-year"; continue
        if need_ebitda and (cur.get("ebitda") is None or (oks[1] and prev.get("ebitda") is None) or (oks[2] and yago.get("ebitda") is None)):
            why = f"{basis} operating profit not derivable (finance cost or expenses missing)"; continue
        qs = [{"q": rf.qlabel(q), "m": cur}, {"q": rf.qlabel(q - 2), "m": prev}, {"q": " ", "m": empty}, {"q": " ", "m": empty}, {"q": rf.qlabel(q - 4), "m": yago}]
        return {"basis": basis, "q": q, "quarters": qs, "note": "arithmetic-checked"}, "ok"
    return None, why

if __name__ == "__main__":
    from bse import BSE
    codes = [x.strip() for x in (os.environ.get("CODES") or "").split(",") if x.strip()]
    since = datetime.strptime(os.environ.get("FROM") or "2026-01-01", "%Y-%m-%d")
    os.makedirs("out", exist_ok=True)
    key = pc.geminikey()
    with BSE(download_folder=tempfile.mkdtemp()) as b:
        for c in codes:
            rows = []
            for tries in range(4):
                try:
                    rows = b.announcements(scripcode=c, from_date=since, to_date=datetime.now(), category="Result").get("Table", []); break
                except Exception as e:
                    p(c, "announcements retry", tries, repr(e)[:50]); time.sleep(5 * (tries + 1))
            rows = [r for r in rows if r.get("ATTACHMENTNAME")]
            if not rows: p(c, "no result PDF"); continue
            r = sorted(rows, key=lambda r: r.get("NEWS_DT", ""))[-1]
            name = r.get("SLONGNAME") or c
            p(c, name, str(r.get("NEWS_DT"))[:10], str(r.get("HEADLINE") or "")[:80])
            content = b""
            for folder in ("AttachLive", "AttachHis"):
                try: rr = requests.get(f"https://www.bseindia.com/xml-data/corpfiling/{folder}/{r['ATTACHMENTNAME']}", headers=pc.UA, timeout=45)
                except Exception: continue
                if rr.content[:4] == b"%PDF": content = rr.content; break
            if not content: p("  PDF not downloadable"); continue
            res, why = read_half_card(content, key, name)
            if not res: p("  not usable:", why); continue
            png = f"out/sme_{name.replace(' ', '_')[:20]}_{rf.qlabel(res['q'])}_{res['basis']}.png"
            v = card.render(name, c, res["basis"], res["quarters"], png, "", half=True)
            p("  rendered", png, "verdict", v)
    publish()
