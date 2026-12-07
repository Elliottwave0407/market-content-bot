"""Standalone probe (7 Dec 2026): for sample BSE codes with no results in our store, print what the BSE result endpoints return.
usage: CODES=532720,545032 python3 scripts/bse_gap_probe.py"""
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ci_out import p, publish
import results_fetcher as rf
from bse import BSE
codes = [c for c in (os.environ.get("CODES") or "").split(",") if c]
names = json.loads(os.environ.get("NAMES") or "{}")
with BSE(download_folder=tempfile.mkdtemp()) as b:
    for c in codes:
        for q in (131, 130):
            try:
                s = rf._get(b, "Corp_detailedResult_Transpose_ng", {"Scrip_cd": c, "Qtr": f"{q:.2f}"})
                t1 = s.get("table1", []) if isinstance(s, dict) else None
                keys = [str(x.get("fld_desc"))[:40] for x in (t1 or [])][:6]
                p(c, "q", q, "standalone type", type(s).__name__, "keys", (list(s.keys())[:6] if isinstance(s, dict) else None), "rows", len(t1 or []), keys)
            except Exception as e:
                p(c, q, "standalone error", type(e).__name__, str(e)[:100])
            try:
                d = rf._cons_call(b, c, names.get(c, ""), q, "")
                p(c, "q", q, "consolidated rows", len(d), list(d.items())[:4])
            except Exception as e:
                p(c, q, "cons error", type(e).__name__, str(e)[:100])
publish()
