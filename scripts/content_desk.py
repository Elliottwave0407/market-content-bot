"""Content desk (1 Jan 2027): one checked draft a day for X, made from data we already hold. Facts only: no grades, no ratings, no buy or sell words.
usage: python3 scripts/content_desk.py auto            the format of the weekday; if its gate fails, the next one in the list
       python3 scripts/content_desk.py make FORMAT     topic | said | radar | breadth | calendar
Env: SEND=1 sends the draft to the PRIVATE Telegram group with Post to X / Posted / Skip (nothing is ever posted to X by this robot). DAY=YYYY-MM-DD, OUT=folder, TOPIC=name.
Every draft is written to store/content_desk/<day>.json with the numbers it used and the gate result. A draft that fails one check is not sent."""
import os, sys, re, json, glob, gzip, time, subprocess, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
IST = dt.timezone(dt.timedelta(hours=5, minutes=30)); NOW = dt.datetime.now(IST)
DAY = os.environ.get("DAY") or NOW.date().isoformat(); SEND = os.environ.get("SEND") == "1"; OUT = os.environ.get("OUT", "out"); os.makedirs(OUT, exist_ok=True)
DR = "store/content_desk"; os.makedirs(DR, exist_ok=True)
NOTE = "For educational purposes only. Not investment advice."
WEEK = {0: ["radar", "topic"], 1: ["said", "topic"], 2: ["topic"], 3: ["said", "topic"], 4: ["topic"], 5: ["breadth", "topic"], 6: ["calendar", "topic"]}      # Monday = 0; breadth on Saturday shows the week's last close
BAD = re.compile(r"\b(buy|sell|accumulate|target price|multibagger|strong buy|hold rating|undervalued|overvalued|recommend\w*|sure shot|guaranteed)\b|\bnan\b|\bNone\b", re.I)
J = lambda p, d=None: json.load(open(p, encoding="utf-8")) if os.path.exists(p) else d

def past():
    return [J(f) for f in sorted(glob.glob(DR + "/20*.json"))]

def used(fmt, days):
    lim = (dt.date.fromisoformat(DAY) - dt.timedelta(days=days)).isoformat()
    return {d.get("subject") for d in past() if d and d["format"] == fmt and lim <= d["day"] < DAY}

def gate(d):
    """Every check must pass. Returns the list of reasons why not."""
    bad = list(d.get("fails") or [])
    for k in ("caption", "tweet"):
        m = BAD.search(d[k])
        if m: bad.append(f"word not allowed in {k}: {m.group(0)}")
    if len(d["caption"]) > 1000: bad.append("caption too long")
    if len(d["tweet"]) > 275: bad.append("post too long")
    if not os.path.exists(d["png"]) or os.path.getsize(d["png"]) < 15000: bad.append("picture missing")
    return bad

# ------------------------------------------------------------ topic: how often a subject comes up in company calls
def season(day):
    y, m = int(day[:4]), int(day[5:7]); q = (m - 1) // 3      # calls held in Jan-Mar are about the December quarter
    return (y, q)
SN = {0: "Dec", 1: "Mar", 2: "Jun", 3: "Sep"}
def sname(s): return f"{SN[s[1]]} {str(s[0] - (1 if s[1] == 0 else 0))[2:]}"

def themes_refresh():
    """count subjects in transcripts that are stored but not counted yet (plain word counting, no AI)"""
    import concall_themes as ct
    recs = ct.load_all(); names = {}
    for f in sorted(glob.glob("store/concalls/*.json*"))[-6:] + sorted(glob.glob("store/concall_facts/*.jsonl"))[-4:]:
        for l in open(f, encoding="utf-8", errors="ignore"):
            try: r = json.loads(l)
            except Exception: continue
            if isinstance(r, dict) and r.get("code"): names[str(r["code"])] = r.get("name") or ""
    n = 0
    for f in glob.glob("store/concall_text/*.txt.gz"):
        k = os.path.basename(f)[:-7]
        if "_" not in k: continue
        code, day = k.rsplit("_", 1)
        if f"{code}|{day}" in recs: continue
        try: w, c, _ = ct.analyze(gzip.open(f, "rt", errors="ignore").read(), name=names.get(code, ""))
        except Exception: continue
        rec = {"key": f"{code}|{day}", "code": code, "name": names.get(code, ""), "day": day, "words": w, "c": c if w >= ct.MIN_WORDS else {}, "v": ct.V}
        if w < ct.MIN_WORDS: rec["skip"] = "short"
        recs[rec["key"]] = rec; n += 1
    if n: ct.save_all(recs)
    print("transcripts newly counted", n)
    return recs

def topic():
    import theme as T, cards_market as CM
    recs = themes_refresh(); Q = J("ops/topic_questions.json", {})
    S = collections.defaultdict(dict)
    for r in recs.values():
        if r.get("skip") or r.get("words", 0) < 1500: continue
        S[season(r["day"])][r["code"]] = r            # one call per company and season
    ks = [k for k in sorted(S) if len(S[k]) >= 300]; cur = ks[-1]; fails = []
    yr = (cur[0] - 1, cur[1])
    sh = lambda t, k: 100 * sum(r["c"].get(t, 0) >= 3 for r in S[k].values()) / len(S[k])
    if yr not in S or len(S[yr]) < 300: fails.append("too few calls a year ago")
    done = used("topic", 75); cand = []
    for t in Q:
        a, b = sh(t, cur), sh(t, yr) if yr in S else 0
        if max(a, b) >= 8 and t not in done: cand.append((abs(a - b), t))
    if not cand: return None
    t = os.environ.get("TOPIC") or max(cand)[1]
    v = [sh(t, k) for k in ks]; a, b = sh(t, cur), sh(t, yr)
    W, H = 10.8, 11.4; fig = T.new_fig(W, H); fx = lambda i: i / W; fy = lambda i: 1 - i / H
    up = a > b; col = T.NAVY
    CM._hdr(fig, W, H, "What companies talk about", f"{t}  |  {sum(len(S[k]) for k in ks):,} company calls read")
    fig.text(fx(0.75), fy(3.0), f"{a:.0f}%", color=col, fontsize=76, fontweight="bold", va="center")
    fig.text(fx(3.35), fy(2.72), f"of companies spoke about it in their", color=T.HEAD, fontsize=19, va="center")
    fig.text(fx(3.35), fy(3.12), f"{sname(cur)} quarter call. A year ago: {b:.0f}%.", color=T.HEAD, fontsize=19, fontweight="bold", va="center")
    ax = fig.add_axes([0.085, 0.30, 0.85, 0.365]); x = range(len(ks))
    bars = ax.bar(x, v, color=[T.NAVY if k == cur else (T.GOLD if k == yr else T.BAR_OLD) for k in ks], width=0.68)
    for i, y in enumerate(v): ax.text(i, y + max(v) * 0.02, f"{y:.0f}%", ha="center", va="bottom", fontsize=16, fontweight="bold" if ks[i] in (cur, yr) else "normal", color=T.TEXT)
    ax.set_xticks(list(x)); ax.set_xticklabels([sname(k) for k in ks], fontsize=14, color=T.HEAD); ax.set_yticks([]); ax.set_ylim(0, max(v) * 1.16)
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(T.BORDER); ax.tick_params(length=0)
    fig.text(fx(0.75), fy(3.82), "Share of companies per results season", color=T.MUTED, fontsize=15, va="center")
    y0 = 8.75; T.panel(fig, fx(0.55), fy(y0 + 1.05), (W - 1.1) / W, 1.05 / H)
    for i, ln in enumerate(CM._wrap(fig, Q[t], 19, "bold", W - 2.0, 2)): fig.text(fx(0.9), fy(y0 + 0.33 + 0.42 * i), ln, color=T.NAVY, fontsize=19, fontweight="bold", va="center")
    CM._foot(fig, W, H, f"Counted when the words come up three times or more in the official call transcript. {len(S[cur]):,} calls in the latest season. It shows how often, not good or bad. {NOTE}")
    T.brand(fig, h_in=1.05, x_right=fx(W - 0.75), top=fy(0.62)); png = f"{OUT}/draft_topic.png"; T.save(fig, png)
    cap = f"What companies talk about: {t}\n{a:.0f}% of companies spoke about it in their {sname(cur)} quarter calls, against {b:.0f}% a year ago ({len(S[cur]):,} and {len(S[yr]):,} calls counted).\n\n{Q[t]}"
    tw = f"{t}: {a:.0f}% of Indian companies talked about it in their {sname(cur)} quarter calls. A year ago it was {b:.0f}%.\n\n{Q[t]}"
    return dict(format="topic", subject=t, png=png, caption=cap, tweet=tw, fails=fails, data={"share": {sname(k): round(z, 1) for k, z in zip(ks, v)}, "calls": {sname(k): len(S[k]) for k in ks}})

# ------------------------------------------------------------ said and delivered: only batches the editor has approved row by row
def said():
    import theme as T, cards_market as CM
    B = [b for b in J("store/said/approved.json", []) if b["id"] not in used("said", 400)]
    if not B: return None
    b = B[0]; R = b["rows"]; fails = [f"{r['name']}: no source" for r in R if not (r.get("said_src") and r.get("own_src"))]
    W, rh = 10.8, 1.02; H = 2.55 + 0.5 + rh * len(R) + 0.2 + 1.0 + 1.55
    fig = T.new_fig(W, H); fx = lambda i: i / W; fy = lambda i: 1 - i / H
    CM._hdr(fig, W, H, "Said and delivered", b["sub"])
    y = 2.75; xs = (0.75, 5.1, 6.95, 9.95)
    for xx, t, ha in zip(xs, ("Company", "Said", "Delivered", b.get("next_head", "")), ("left", "center", "center", "right")): fig.text(fx(xx), fy(y), t, color=T.MUTED, fontsize=15, fontweight="bold", ha=ha, va="center")
    y += 0.3
    for i, r in enumerate(R):
        T.panel(fig, fx(0.55), fy(y + rh - 0.1), (W - 1.1) / W, (rh - 0.1) / H, r=0.008)
        m = y + (rh - 0.1) / 2
        fig.text(fx(0.8), fy(m - 0.16), r["name"], color=T.TEXT, fontsize=19, fontweight="bold", va="center"); fig.text(fx(0.8), fy(m + 0.2), "said on " + dt.date.fromisoformat(r["said_day"]).strftime("%d %b %Y"), color=T.MUTED, fontsize=12.5, va="center")
        fig.text(fx(5.1), fy(m), r["said"], color=T.HEAD, fontsize=20, ha="center", va="center"); fig.text(fx(6.95), fy(m), r["did"], color=T.NAVY, fontsize=23, fontweight="bold", ha="center", va="center")
        if r.get("next"): fig.text(fx(9.95), fy(m), r["next"], color=T.HEAD, fontsize=17, ha="right", va="center")
        y += rh
    y += 0.2; T.panel(fig, fx(0.55), fy(y + 0.95), (W - 1.1) / W, 0.95 / H)
    for i, ln in enumerate(CM._wrap(fig, b["question"], 18, "bold", W - 2.0, 2)): fig.text(fx(0.9), fy(y + 0.29 + 0.39 * i), ln, color=T.NAVY, fontsize=18, fontweight="bold", va="center")
    CM._foot(fig, W, H, f"{b['foot']} {NOTE}")
    T.brand(fig, h_in=1.05, x_right=fx(W - 0.75), top=fy(0.62)); png = f"{OUT}/draft_said.png"; T.save(fig, png)
    return dict(format="said", subject=b["id"], png=png, caption=b["caption"], tweet=b["tweet"], fails=fails, data=R)

# ------------------------------------------------------------ calendar: results due in the next 7 days
def calendar():
    import tempfile, theme as T, cards_market as CM
    from bse import BSE
    a = dt.date.fromisoformat(DAY); b = a + dt.timedelta(days=7)
    L = None
    for k in range(6):      # BSE often answers slowly: six tries over about eight minutes
        try:
            with BSE(download_folder=tempfile.mkdtemp()) as x: L = x.resultCalendar(dt.datetime.combine(a, dt.time()), dt.datetime.combine(b, dt.time()))
            break
        except Exception as e: print("calendar try", k + 1, type(e).__name__, str(e)[:80]); time.sleep(30 * (k + 1))
    if L is None: raise RuntimeError("BSE did not answer")
    mc = {str(v.get("s")): (k, v) for k, v in J("store/mcap/mcap.json").items()}; by = collections.defaultdict(dict); n = 0
    print("calendar rows", len(L), str(L[:1])[:300])
    for r in L:
        c = str(r.get("scrip_Code") or r.get("SCRIP_CD") or r.get("scripcode") or ""); d = str(r.get("meeting_date") or r.get("Meeting_Date") or "")
        for f in ("%d %b %Y", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y", "%Y%m%d", "%d %B %Y"):
            try: d = dt.datetime.strptime(d.strip()[:19], f).date(); break
            except Exception: pass
        if not isinstance(d, dt.date) or not a <= d <= b: continue
        m = (mc.get(c) or (None, {}))[1]; by[d][c] = (m.get("m") or 0, re.sub(r"\s+(Ltd\.?|Limited)\.?$", "", (r.get("Long_Name") or r.get("short_name") or c).strip(), flags=re.I))
    n = sum(len(v) for v in by.values())
    big = sum(z[0] >= 1000 for v in by.values() for z in v.values())
    if n < 8 or big < 4: print("calendar:", n, "results due,", big, "from companies above Rs 1,000 crore: not worth a card"); return None
    D = sorted(by); rows = sum(min(len(by[d]), 8) for d in D); W = 10.8; H = 2.5 + sum(0.75 + 0.42 * ((min(len(by[d]), 8) + 1) // 2) + 0.25 for d in D) + 1.6
    fig = T.new_fig(W, H); fx = lambda i: i / W; fy = lambda i: 1 - i / H
    CM._hdr(fig, W, H, "Results due this week", f"{a:%d %b} to {b:%d %b %Y}  |  {n} companies"); y = 2.45
    for d in D:
        v = sorted(by[d].values(), reverse=True); k = (min(len(v), 8) + 1) // 2; h = 0.75 + 0.42 * k
        T.panel(fig, fx(0.55), fy(y + h), (W - 1.1) / W, h / H, r=0.008); fig.text(fx(0.8), fy(y + 0.36), f"{d:%a %d %b}", color=T.NAVY, fontsize=18, fontweight="bold", va="center")
        fig.text(fx(W - 0.8), fy(y + 0.36), f"{len(v)} companies" if len(v) > 1 else "1 company", color=T.MUTED, fontsize=14, ha="right", va="center")
        for i, z in enumerate(v[:8]): fig.text(fx(0.8 + 4.7 * (i % 2)), fy(y + 0.8 + 0.42 * (i // 2)), z[1][:30], color=T.TEXT, fontsize=17, va="center")
        y += h + 0.25
    CM._foot(fig, W, H, f"Largest companies by market value shown for each day. Dates are from BSE and can change. {NOTE}")
    T.brand(fig, h_in=1.05, x_right=fx(W - 0.75), top=fy(0.62)); png = f"{OUT}/draft_calendar.png"; T.save(fig, png)
    big = [z[1] for d in D for z in sorted(by[d].values(), reverse=True)[:2]][:6]
    cap = f"Results due {a:%d %b} to {b:%d %b}: {n} companies.\nIncludes " + ", ".join(big) + ".\n\nWhich one are you waiting for?"
    return dict(format="calendar", subject=DAY, png=png, caption=cap, tweet=cap[:270], fails=[], data={str(d): {c: z[1] for c, z in by[d].items()} for d in D})

def run(cmd, env):
    r = subprocess.run([sys.executable, *cmd], env={**os.environ, **env}, capture_output=True, text=True); print(r.stdout[-1500:], r.stderr[-800:]); return r
def radar():
    png = f"{OUT}/draft_radar.png"; r = run(["scripts/esm_radar.py"], {"OUT": png, "SEND": "0", "SHORT": "1"})
    m = re.search(r"\| NSE \((\d+), (\d+), (\d+), (\d+), (\d+).*?\| BSE \((\d+), (\d+), (\d+), (\d+), (\d+)", r.stdout)
    if r.returncode or not m: return None
    n = list(map(int, m.groups())); ev = J("store/esm_history/events.json"); last = max(e["eff"] for e in ev); fails = []
    if (dt.date.fromisoformat(DAY) - dt.date.fromisoformat(last)).days > 7: fails.append("watch list older than a week: " + last)
    bn = J("store/esm/bse_latest.json")["notice"][:8]; bd = dt.datetime.strptime(bn, "%Y%m%d").date()
    if (dt.date.fromisoformat(DAY) - bd).days > 7: fails.append(f"BSE watch list is from {bd}")
    cap = (f"SME stocks on the exchange watch list (ESM)\nNSE Emerge: {n[0]} stocks, {n[3]} entered and {n[4]} left in the last 7 days.\nBSE SME: {n[5]} stocks, {n[8]} entered and {n[9]} left.\n\n"
           "On this list a stock trades only for delivery, with a 5% or 2% daily limit. Check yours before the next order.")
    tw = f"SME stocks under extra surveillance (ESM): NSE {n[0]}, BSE {n[5]}. In the last 7 days {n[3] + n[8]} entered and {n[4] + n[9]} left.\n\nDelivery only, 5% or 2% daily limit. Is one of yours on it?"
    return dict(format="radar", subject=last, png=png, caption=cap, tweet=tw, fails=fails, data={"nse": n[:5], "bse": n[5:], "list_date": last})
def breadth():
    import prices2, cards_market as cm
    prices2.ensure(days_back=430, log=print); b = prices2.breadth_segments(prices2.load(), {k: v["m"] for k, v in J("store/mcap/mcap.json").items() if v.get("m")});      # our stored list: the live one sometimes comes back half empty
    A, S = b["all"], b["seg"]; png = f"{OUT}/draft_breadth.png"; cm.render_mood4(b, png)
    fails = [] if (dt.date.fromisoformat(DAY) - dt.date.fromisoformat(b["date"])).days <= 4 else ["prices are old: " + b["date"]]
    for k, n, need in [("all", A["n"], 3500), ("Large & Mid", S["Large & Mid"]["n"], 400), ("Small & Micro", S["Small & Micro"]["n"], 2000), ("SME", S["SME"]["n"], 500)]:
        if n < need: fails.append(f"{k}: only {n} stocks, {need} needed")
    d = dt.date.fromisoformat(b["date"]); pc = lambda s, k: f"{s[k]:.0f}%"
    cap = (f"Market breadth, {d:%d %b %Y} ({A['n']:,} stocks)\n{pc(A, 'above_200')} of stocks are above their 200-day average, {pc(A, 'above_50')} above the 50-day.\n"
           + "\n".join(f"{k}: {pc(S[k], 'above_200')} above 200-day, {pc(S[k], 'above_50')} above 50-day" for k in ("Large & Mid", "Small & Micro", "SME")) + "\n\nThe index tells you about 50 companies. This tells you about the rest.")
    tw = f"{pc(A, 'above_200')} of {A['n']:,} Indian stocks are above their 200-day average ({d:%d %b}).\nLarge and mid: {pc(S['Large & Mid'], 'above_200')}\nSmall and micro: {pc(S['Small & Micro'], 'above_200')}\nSME: {pc(S['SME'], 'above_200')}\n\nThe index shows 50 companies. This shows the rest."
    return dict(format="breadth", subject=b["date"], png=png, caption=cap, tweet=tw, fails=fails, data=b)

def font():
    """Inter if the machine has it, so every card of the desk looks the same"""
    try:
        import matplotlib
        from matplotlib import font_manager as fm
        have = {f.name for f in fm.fontManager.ttflist}
        if "Inter" not in have:
            for x in glob.glob("/usr/share/fonts/**/Inter-*.?tf", recursive=True): fm.fontManager.addfont(x)
        matplotlib.rcParams["font.family"] = ["Inter", "DejaVu Sans"] if "Inter" in {f.name for f in fm.fontManager.ttflist} else ["DejaVu Sans"]
    except Exception as e: print("font", str(e)[:80])
font()
F = dict(topic=topic, said=said, calendar=calendar, radar=radar, breadth=breadth)
def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "auto"; order = [sys.argv[2]] if mode == "make" else WEEK[dt.date.fromisoformat(DAY).weekday()] + ["said", "topic"]
    f = f"{DR}/{DAY}.json"; old = J(f)
    if mode == "auto" and old and old.get("sent"): print("today's draft is already out:", old["format"]); return
    tried = []
    for k in dict.fromkeys(order):
        try: d = F[k]()
        except Exception as e: tried.append(f"{k}: {type(e).__name__} {str(e)[:120]}"); continue
        if not d: tried.append(f"{k}: nothing to show"); continue
        bad = gate(d)
        if bad: tried.append(f"{k}: blocked ({'; '.join(bad)})"); continue
        d.update(day=DAY, at=NOW.isoformat()[:16], tried=tried, sent=False)
        if SEND:
            import market_posts as mp
            mp.SEND = True; d["sent"] = bool(mp.post([(d["png"], d["caption"], d["tweet"])]))
        d["png"] = os.path.basename(d["png"])
        if mode == "auto": json.dump(d, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
        print("DRAFT", d["format"], d["subject"], "sent", d["sent"], "tried", tried); print(d["caption"]); print("---\n" + d["tweet"], len(d["tweet"])); return
    print("NO DRAFT today:", tried); sys.exit(1)
if __name__ == "__main__": main()
