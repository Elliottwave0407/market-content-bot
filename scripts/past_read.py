"""Read the concalls and decks filed 2018 to March 2024 with the same reader and the same word-for-word quote check as the live engine. Calls first, newest first, then decks.
Listing store/past_listing/merged.jsonl -> store/past_calls/YYYY-MM.jsonl and store/past_decks/YYYY-MM.jsonl. Kept apart from the live stores, so no page changes. Only companies still listed. Env: MAXN, BUDGET_MIN, WORKERS, ONLY (call|deck)."""
import os, sys, json, time, re, glob, collections
os.environ.setdefault("SCHEMA_V", "4")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import fitz
import ppt_ingest as PI
from ppt_prompt import PPT_PROMPT
import concall_extract as CE
from ci_out import p, publish
P_CALL = CE.PROMPT4; T0 = time.time(); MAXN = int(os.environ.get("MAXN") or "0"); BUDGET = float(os.environ.get("BUDGET_MIN") or "140"); W = int(os.environ.get("WORKERS") or "8"); ONLY = os.environ.get("ONLY") or ""
def call(prompt, tok, text):
    CE.PROMPT, CE.MAXTOK = prompt, tok
    for m in CE.MODELS:
        g = PI.call_p(m, text)
        if g is not None: return g, m.split("/")[-1]
    return None, None
def read_call(d):
    c = PI.fetch([(d["src"], d["url"])] + [(a["src"], a["url"]) for a in d.get("alts", [])])
    if not c: return {"status": "no_download"}
    try: doc = fitz.open(stream=c, filetype="pdf"); t = CE.prep("\n".join(pg.get_text() for pg in doc))
    except Exception: return {"status": "not_pdf"}
    n = len(t.split())
    if n < 1000: return {"status": "short_or_scanned", "words": n}
    raw = []; bad = 0; used = None; chs = CE.chunks(t)
    for ch in chs:
        g, m = call(P_CALL, 9000, ch)
        if g is None: bad += 1; continue
        used = m; raw += g.get("items") or []
    if bad == len(chs): return None
    ok = CE.verify(raw, t); return {"status": "read", "words": n, "model": used, "n_raw": len(raw), "n_ok": len(ok), "items": ok}
def read_deck(d): CE.PROMPT, CE.MAXTOK = PPT_PROMPT, 6000; return PI.read(d)
docs = [json.loads(l) for l in open("store/past_listing/merged.jsonl", encoding="utf-8")]; docs = [d for d in docs if d.get("isin")]
st = collections.Counter(); left = {}; prog = 0
for lane, fn, dr in (("call", read_call, "store/past_calls"), ("deck", read_deck, "store/past_decks")):      # one kind at a time: the prompt is shared by the threads
    os.makedirs(dr, exist_ok=True); done = set(); nod = collections.Counter()
    for f in glob.glob(dr + "/20*.jsonl"):
        for l in open(f, encoding="utf-8"):
            r = json.loads(l)
            if r["status"] == "no_download":
                nod[r["key"]] += 1
                if nod[r["key"]] < 3: continue
            done.add(r["key"])
    kk = lambda d: f"{d['key']}|{d['day']}"
    todo = sorted((d for d in docs if d["k"] == lane and kk(d) not in done), key=lambda d: d["day"], reverse=True); left[lane] = len(todo)
    if ONLY and ONLY != lane: continue
    p(lane, "to read", len(todo), "already", len(done)); it = iter(todo); ex = ThreadPoolExecutor(W); pend = {}; tick = 0; more = True
    # rolling pool: a slow document no longer holds up the others; the last ones get 6 minutes to finish
    while True:
        up = (time.time() - T0) / 60 < BUDGET and not (MAXN and prog + len(pend) >= MAXN)
        while up and more and len(pend) < W + 2:
            d = next(it, None)
            if d is None: more = False; break
            pend[ex.submit(fn, d)] = d
            if MAXN and prog + len(pend) >= MAXN: break
        if not pend or (time.time() - T0) / 60 > BUDGET + 6: break
        for f in wait(list(pend), timeout=60, return_when=FIRST_COMPLETED).done:
            d = pend.pop(f)
            try: r = f.result()
            except Exception as e: st["error " + type(e).__name__] += 1; r = None
            if r is None: st["failed"] += 1; continue
            if r["status"] == "read": r["at"] = time.strftime("%Y-%m-%d %H:%M")
            with open(f"{dr}/{d['day'][:7]}.jsonl", "a", encoding="utf-8") as h: h.write(json.dumps({"key": kk(d), "isin": d["isin"], "name": d["name"], "day": d["day"], "filed": d["at"], "url": d["url"], **r}, ensure_ascii=False) + "\n")
            prog += 1; left[lane] -= 1; st[lane + " " + r["status"]] += 1; st["facts"] += r.get("n_ok", 0)
            if prog // 25 > tick: tick = prog // 25; p("progress", prog, dict(st), f"{(time.time() - T0) / 60:.0f} min")
    ex.shutdown(wait=False, cancel_futures=True); p("lane end", lane, prog, dict(st), f"{(time.time() - T0) / 60:.0f} min")
    if left[lane] > 0 and not ONLY: break      # finish calls before decks
json.dump({"remaining": sum(left.values()), "by": left, "progressed": prog, "stats": dict(st)}, open("store/past_listing/_state.json", "w")); p("end", dict(st), "left", left, "why", dict(PI.WHY))
publish(); sys.stdout.flush(); os._exit(0)
