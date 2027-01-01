"""Probe: does the free Mistral key read a scanned result PDF (OCR)? Prints sizes and the first table only. Posts nothing, stores nothing."""
import os, base64, json, time, requests
K = os.environ.get("MISTRAL_API_KEY", "").strip()
for att in [x for x in os.environ.get("ATTS", "").split(",") if x]:
    b = b""
    for f in ("AttachLive", "AttachHis"):
        r = requests.get(f"https://www.bseindia.com/xml-data/corpfiling/{f}/{att}", headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.bseindia.com/"}, timeout=60)
        if r.content[:4] == b"%PDF": b = r.content; break
    t = time.time()
    r = requests.post("https://api.mistral.ai/v1/ocr", headers={"Authorization": "Bearer " + K}, json={"model": "mistral-ocr-latest", "document": {"type": "document_url", "document_url": "data:application/pdf;base64," + base64.b64encode(b).decode()}}, timeout=180)
    print(att, round(len(b) / 1e6, 1), "MB HTTP", r.status_code, round(time.time() - t, 1), "s", {k: v for k, v in r.headers.items() if "ratelimit" in k.lower()} if r.status_code != 200 else "")
    if r.status_code != 200: print(r.text[:300]); continue
    P = r.json()["pages"]; md = "\n".join(p["markdown"] for p in P); i = md.lower().find("revenue from operation"); print("pages", len(P), "chars", len(md)); print(md[max(0, i - 500): i + 1800] if i >= 0 else md[:800]); print("-----")
