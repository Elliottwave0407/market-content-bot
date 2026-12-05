import json, os
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store") + "/"
p = R + "annual_report_deep/_priority.json"
L = json.load(open(p)) if os.path.exists(p) else []
def todo(i):
    fn = R + "annual_report_deep/%s_2026.json" % i
    if not os.path.exists(fn): return True
    try:
        d = json.load(open(fn)); return (not d.get("skip")) and d.get("chunks_ok") is not None and int(d["chunks_ok"]) < int(d["chunks"]) and int(d.get("reread") or 0) < 2    # partial read counts as work left
    except Exception: return True
print(sum(1 for i in L if todo(i)))
