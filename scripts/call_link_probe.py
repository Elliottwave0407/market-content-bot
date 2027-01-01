"""Probe (1 Jan 2027): 252 companies (L&T, Axis, Kotak, Maruti ...) file only a cover letter for their call; the transcript sits on the company's own website behind a link. Opens 40 such letters and prints which links they hold and whether they lead to a PDF with text. Posts and stores nothing."""
import json, glob, os, re, io, time, random, collections, subprocess, tempfile, requests, datetime as dt
from pypdf import PdfReader
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9"}
mc = json.load(open("store/mcap/mcap.json")); cap = {str(v.get("s")): v.get("m") or 0 for v in mc.values()}; S = {}
for f in sorted(glob.glob("store/concall_facts/20*.jsonl")):
    for l in open(f):
        r = json.loads(l)
        if str(r.get("skip")) in ("short_or_scanned", "no_text") and (r.get("words") or 0) < 400: S[r["code"]] = r
L = sorted(S.values(), key=lambda r: -cap.get(str(r["code"]), 0)); L = L[:25] + random.Random(2).sample(L[25:], 15); c = collections.Counter()
for r in L:
    try:
        b = b""
        for u in (r["src"], r["src"].replace("AttachLive", "AttachHis")):
            q = requests.get(u, headers={**UA, "Referer": "https://www.bseindia.com/"}, timeout=60)
            if q.content[:1024].find(b"%PDF") >= 0: b = q.content; break
        rd = PdfReader(io.BytesIO(b)); U = []; t = " ".join((p.extract_text() or "") for p in rd.pages)
        for p in rd.pages:
            for a in p.get("/Annots") or []:
                x = (a.get_object().get("/A") or {})
                if x.get("/URI"): U.append(str(x["/URI"]))
        U += re.findall(r"https?://[^\s\)>\]]+", re.sub(r"(?<=[/\-_\.])\s+(?=[a-zA-Z0-9])", "", t)); U = [u.rstrip(".,;") for u in dict.fromkeys(U) if "mailto" not in u and "bseindia" not in u and "nseindia" not in u]
        best = "no link"
        for u in U[:5]:
            try:
                z = requests.get(u, headers=UA, timeout=45)
                if z.content[:1024].find(b"%PDF") >= 0:
                    with tempfile.NamedTemporaryFile(suffix=".pdf") as fh:
                        fh.write(z.content); fh.flush(); n = len(subprocess.run(["pdftotext", fh.name, "-"], capture_output=True, text=True, timeout=90).stdout.split())
                    best = "TRANSCRIPT" if n > 2500 else f"pdf, {n} words"; print("  ", u[:120], best, n); 
                    if n > 2500: break
                elif best == "no link": best = f"web page {z.status_code}"
            except Exception as e: best = best if best != "no link" else "error " + type(e).__name__
        c[best.split(",")[0]] += 1; print(r["name"], r["day"], "pages", len(rd.pages), "links", len(U), "->", best, U[:2] if not best.startswith("TRANS") else "", flush=True)
    except Exception as e: c["letter not read"] += 1; print(r["name"], "error", repr(e)[:80])
print("RESULT", dict(c))
