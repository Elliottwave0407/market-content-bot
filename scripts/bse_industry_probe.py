"""Read-only probe: BSE scrip list (via the bse library) industry for companies our sector map lacks. Prints counts only."""
import json, sys, tempfile
sys.path.insert(0, "scripts")
from ci_out import p, publish
from bse import BSE
try:
    b = BSE(download_folder=tempfile.mkdtemp()); rows = []
    p("groups", list(b.valid_groups)[:40] if hasattr(b, "valid_groups") else None)
    for g in (list(b.valid_groups) if hasattr(b, "valid_groups") else ["A", "B", "T", "X", "XT", "Z", "M", "MT", "XD", "ZP"]):
        try:
            r = b.listSecurities(group=g); rows += r; p("group", g, len(r))
        except Exception as e: p("group", g, "failed", repr(e)[:80])
    p("rows", len(rows)); p("keys", list(rows[0].keys()) if rows else None); p("sample", json.dumps(rows[:2])[:600])
    sm = json.load(open("store/sector_map/sector_unified.json"))
    none = {v["isin"] for v in sm.values() if v.get("isin") and not v.get("sector")}
    ik = next((k for k in (rows[0] if rows else {}) if "ISIN" in k.upper()), None); nk = next((k for k in (rows[0] if rows else {}) if "INDUSTRY" in k.upper()), None)
    ind = {x.get(ik): x.get(nk) for x in rows}
    hit = [i for i in none if ind.get(i)]; p("unclassified", len(none), "with BSE industry", len(hit), "distinct industries", len({v for v in ind.values() if v}))
    p("examples", [ind[i] for i in hit[:12]])
except Exception as e: p("failed", repr(e)[:300])
publish()
