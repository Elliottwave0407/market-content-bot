"""Repair the results post log (store/results/*.jsonl). usage: python3 scripts/repair_results_log.py [--apply] [months...]
Problem (found 3 Dec 2026): stub posts ("Numbers not shown") were logged with the previous card's name, numbers and verdict (card.LAST was stale), under that
company's key. 795 rows, 587 of them carrying a verdict, belonged to a different company than their caption. store.log_result now blocks new ones.
Repair: for each row whose caption does not start with its stored name, remove the card-derived fields (name, ticker, basis, quarters, yprev, verdict, score,
rating_version, rating_detail), keep the caption, filing time, route and Telegram ids, move the old key to orig_key and re-key as stale|<md5 of caption>.
The original file stays recoverable from git history (the commit before this repair). Without --apply it only reports."""
import sys, os, json, glob, hashlib
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store", "results")
APPLY = "--apply" in sys.argv
months = [a for a in sys.argv[1:] if not a.startswith("--")]
CARD_FIELDS = ("name", "ticker", "basis", "quarters", "yprev", "verdict", "score", "rating_version", "rating_detail", "half_yearly", "unit")
tot = fixed = verdict_rows = 0
for f in sorted(glob.glob(ROOT + "/*.jsonl")):
    if months and os.path.basename(f)[:7] not in months: continue
    rows = []; changed = False
    for l in open(f, encoding="utf-8"):
        l = l.strip()
        if not l: continue
        try: r = json.loads(l)
        except Exception: continue
        tot += 1
        nm = (r.get("name") or "").strip(); cap = r.get("caption") or ""
        if not r.get("key", "").startswith("stale|") and not (nm and cap.startswith(nm[:12])):
            fixed += 1; verdict_rows += bool(r.get("verdict"))
            old = r["key"]
            for k in CARD_FIELDS: r.pop(k, None)
            r["key"] = "stale|" + hashlib.md5(cap.encode()).hexdigest()[:12]
            r["orig_key"] = old; r["repaired"] = "card state belonged to another company; removed 2026-12-03"
            changed = True
        rows.append(r)
    if changed:
        seen = {}
        for r in rows: seen[r["key"]] = r            # same caption logged twice -> keep the last
        out = list(seen.values())
        print(os.path.basename(f), "rows", len(rows), "->", len(out))
        if APPLY:
            tmp = f + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                for r in out: fh.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
            os.replace(tmp, f)
print("rows", tot, "| mismatched", fixed, "| of which carried a verdict", verdict_rows, "| applied" if APPLY else "| dry run")
