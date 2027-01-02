"""What kind of filing is this? BSE's public feed gives only the company's own words, no category. This works out BSE's category and sub-category from them.
Learned from and tested on 26,575 filings of October to December 2026, where both were known (python3 scripts/bse/kind.py = test)."""
import re
Q = r"(?:quarter|half[\s-]?year|nine months|year|q[1-4]|h[12]|fy)"
RULES = [  # first match wins
    ("Others", "Trading Window", r"trading window|window (?:for|shall|will)[^.]{0,60}clos"),
    ("Others", "Newspaper Publication", r"news\s?paper|published in (?:the )?(?:news|financial express|business)|advertisement"),
    ("AGM/EGM", "AGM/EGM", r"scrutini[sz]er|voting results?|postal ballot|e-voting|annual general meeting|extra\s?-?ordinary general meeting|\begm\b|\bagm\b"),
    ("Others", "Reg. 34 (1) Annual Report", r"annual report (?:for|of|along|20)|(?:submission|copy|enclos\w+|attach\w+|notice)[^.]{0,60}annual report|reg(?:ulation)?\.? ?34 ?\(1\)"),
    ("Others", "Certificate", r"reg(?:ulation)?\.? ?74|reg(?:ulation)?\.? ?40 ?\(|certificate (?:under|in terms|from|of interest|of payment)|interest payment|redemption of (?:ncd|non|debenture|commercial)|commercial paper|confirmation certificate|depositories and participants"),
    ("Company Update", "Loss of Share Certificates", r"loss of|duplicate share|lost share|share certificate"),
    ("Insider Trading / SAST", "SAST", r"reg(?:ulation)?\.? ?(?:29|30|31) ?\(?\d?\)?[^.]{0,40}(?:sast|substantial|takeover)|substantial acquisition of shares|sebi ?\(?sast"),
    ("Insider Trading / SAST", "Insider Trading", r"reg(?:ulation)?\.? ?7 ?\(2\)|form ?c\b|prohibition of insider trading"),
    ("Company Update", "Allotment of ESOP / ESPS", r"(?:allot|grant)[^.]{0,80}(?:esop|stock option|employee)|(?:esop|stock option|espp?s?)\b[^.]{0,60}(?:allot|grant|exercise)"),
    ("Company Update", "Earnings Call Transcript", r"transcript"),
    ("Company Update", "Analyst / Investor Meet", r"audio|video recording|earning.{0,4}s? call|(?:analysts?|inve(?:s)?tors?)[^.]{0,25}(?:participants|meet|call)|meetings? (?:scheduled )?with[^.]{0,40}(?:analyst|investor)|(?:annual|india|investor|global)[^.]{0,30}conference|recording of|earnings? (?:conference )?call|conference call|con-?call|investors?['’]?s? ?(?:/|&|and|or)? ?analysts?['’]?s? ?(?:meet|call|conf|con)|analysts?['’]?s? ?(?:/|&|and|or)? ?(?:institutional )?investors?['’]?s? ?(?:meet|call|conf|con)|(?:investor|analyst|institutional)s?['’]?s? (?:meet|conference|call)|non-?deal road|road ?show|one.on.one|group meeting|plant visit|schedule of[^.]{0,30}(?:meet|call)"),
    ("Company Update", "Investor Presentation", r"(?:investors?|earnings?|corporate|results?|analysts?|company|financial|performance)['’]?s?['’]? presentation|presentation (?:on|for|to|made|under|in|of|titled|dated)|\bpresentation\b|investor deck|fact ?sheet"),
    (" Corp Action", "Daily Buy Back of equity shares", r"daily (?:report|buy)|buy-?back[^.]{0,80}(?:daily|report)|report on[^.]{0,20}buy-?back"),
    ("Company Update", "Press Release / Media Release", r"press[\s-]?release|media[\s-]?release|news release|press note|press statement"),
    ("Board Meeting", "Board Meeting Intimation", r"(?:meeting of the board|board meeting|meeting of board)[^.]{0,120}(?:is scheduled|will be held|to be held|scheduled to be|shall be held|inter.?alia,? to consider)|intimation of (?:the )?board meeting|prior intimation|to consider and (?:approve|take)"),
    ("Company Update", "Credit Rating", r"credit rating|\bcrisil\b|\bicra\b|care ratings|india ratings|acuit|infomerics|brickwork|reaffirmed?[^.]{0,40}rating|issuer rating|(?:updates?|revision|intimation)[^.]{0,30}ratings?\b|\bcare [abcd]{1,3}\b|moody|ind-ra|\besg\b[^.]{0,30}(?:score|rating)|rating[^.]{0,40}(?:assigned|upgrad|downgrad|reaffirm|withdraw)"),
    ("Company Update", "Resignation of Chief Financial Officer (CFO)", r"resign[^.]{0,80}(?:chief financial|cfo\b)|(?:chief financial officer|cfo)\b[^.]{0,60}resign"),
    ("Company Update", "Resignation of Managing Director", r"resign[^.]{0,60}managing director|managing director[^.]{0,60}resign"),
    ("Company Update", "Resignation of Chief Executive Officer (CEO)", r"resign[^.]{0,60}(?:chief executive|ceo\b)"),
    ("Company Update", "Clarification", r"^(?:please find |attached |herewith |the |your letter.{0,90}|submission of |letter |kindly |find ){0,6}clarification|clarification (?:sought|letter|on|regarding)|delay in submission|movement in (?:the )?price"),
    ("Company Update", "Change of Name", r"change (?:of|in) (?:the )?name"),
    ("Result", "Financial Results", rf"^(?:.{{0,90}})?(?:un-?\s?audited|audited|standalone|consolidated|quarterly|half[\s-]?yearly|annual|financial)[^.]{{0,60}}(?:financial )?results?\b(?![^.]{{0,40}}(?:call|meet))|financial results? (?:for|of) (?:the )?{Q}|integrated (?:filing|finance)|limited review|results? for (?:the )?{Q}"),
    ("Board Meeting", "Outcome of Board Meeting", r"outcome|board of directors[^.]{0,120}(?:meeting held|held today|have|has)[^.]{0,60}(?:approv|consider|recommend)|(?:board meeting|meeting of the board)[^.]{0,60}held (?:on|today)|board (?:has )?approved|at (?:its|their|the) meeting held"),
    ("Company Update", "Scheme of Arrangement", r"scheme of (?:arrangement|amalgamation|merger)|amalgamation|demerger"),
    ("Company Update", "Litigation / Regulatory order", r"order[^.]{0,30}(?:passed|issued) by|(?:demand|assessment|adjudicat\w*|penalty|tax|court|tribunal|nclt|nclat|gst|customs|excise|sebi|rbi|interim|recovery|attachment) orders?\b|order.{0,90}(?:commissioner|gst|income.?tax|customs|excise|court|tribunal|authority|assessing officer|department of|nclt)|(?:commissioner|income.?tax|gst|customs|court|tribunal|authority).{0,90}\borders?\b|show cause|monetary penalty|imposition of"),
    ("Company Update", "Award of Order / Receipt of Order", r"(?:receiv|secur|bag|award|win|won|letter of (?:award|intent|acceptance)|\bloa\b|\bloi\b|purchase|work|new|export|supply).{0,60}\borders?\b|\borders?\b[^.]{0,50}(?:worth|valued?|aggregating|amounting|received|from)|letters? of (?:award|acceptance|intent)|notifications? of award|(?:receipt|bagging|receiving|receipt) of[^.]{0,40}(?:order|award|contract)|order details|\bl-?1 bidder|lowest bidder|contract (?:worth|from|award|valued)|(?:award|receipt|secured|bagged)[^.]{0,40}contract"),
    ("Company Update", "Sale or disposal", r"(?:sale|disposal|divest\w*|disinvest\w*|dilution|transfer)[^.]{0,50}(?:stake|sharehold|subsidiar|undertaking|unit|division|business|share capital)|slump sale|ceas\w+ to be (?:a |an )?(?:\w+ )?(?:subsidiary|associate)"),
    ("Company Update", "Acquisition", r"acqui(?:re|sition|red|ring)|incorporat(?:ion|ed)|step.?down subsidiar|subsidiar[yi]|wholly[\s-]owned subsidiary|share purchase agreement|investment in|stake in|further investment"),
    ("Company Update", "Joint Venture", r"joint venture"),
    ("Company Update", "Memorandum of Understanding /Agreements", r"memorandum of understanding|\bmou\b|agreement with|entered into (?:an?|the) [^.]{0,40}agreement|strategic (?:partnership|alliance|collaboration)"),
    ("Company Update", "Qualified Institutional Placement", r"qualified institution"),
    ("Company Update", "Preferential Issue", r"preferential"),
    ("Company Update", "Issue of Securities", r"issue (?:and allotment )?of (?:equity|securities|shares|warrants|ncd|non|debenture)|rights issue|rais(?:e|ing) (?:of )?funds?|fund ?rais|allotment"),
    ("Corp. Action", "Bonus", r"bonus (?:issue|share|equity)"),
    ("Corp. Action", "Sub-division / Stock Split", r"sub-?\s?division|stock split|split of"),
    ("Corp. Action", "Dividend", r"dividend|record date"),
    ("Company Update", "Buy back", r"buy-?\s?back"),
    ("Company Update", "Strikes /Lockouts / Disturbances", r"\bfire\b|strike|lock-?out|disruption|flood|accident"),
    ("Company Update", "Change in Management", r"appoint|re-?appoint|candidature|re-?designat|designation|tenure|composition of the board|board composition|compliance officer|chief (?:financial|executive|operating) officer|resign|cessation|ceased|retire|director|key managerial|auditor|company secretary|change in management|senior management"),
]
RX = [(c, s, re.compile(p, re.I)) for c, s, p in RULES]
PLAIN = set("please kindly pls find the enclosed enclose attached attach herewith as per attachment attachement file letter pdf refer see we are enclosing submitting submit hereby intimation disclosure announcement under pursuant to in of and with for read regulation regulations reg sebi lodr listing obligation obligations requirement requirements disclosures schedule iii part a para compliance submission information record records your kind our this is above subject matter captioned sir madam dear stock exchange exchanges bse nse securities board india amended time from thereof provision provisions detailed details detail enclosure same document on dated date company limited ltd informed inform wish you that has have by an copy relation regard regarding".split())
def vague(t): return all(w in PLAIN or w.isdigit() for w in re.findall(r"[a-z0-9]+", t.lower()))
NEWS = re.compile(r"usfda|us fda|\banda\b|approval|launch|commission|milestone|unveil|partner|collaborat|record (?:high|quarter)|highest|recogni[sz]ed|wins?\b|awarded|achiev|inaugurat|business update|revenue|sales (?:figures|update|volume)|provisional business|growth|commences?|signs?\b|expands?|capacity", re.I)
def kind(t):
    """-> (category, sub-category); ('', '') when the words say nothing (then only the document can tell)"""
    t = re.sub(r"\s+", " ", t or "").strip()
    if vague(t[:400]): return "", ""
    for c, s, r in RX:
        if r.search(t[:900]): return c, s
    if NEWS.search(t[:300]) and not re.match(r"(?:pursuant|intimation|disclosure|submission|with reference|in terms)", t, re.I): return "Company Update", "Press Release / Media Release"
    return "Company Update", "General"
def subject(c, s, t=""):
    """A subject line as BSE writes it, from the sub-category"""
    if c == "Result": return (t[:230] or "Financial Results")      # the quarter is read from the subject line
    if s == "Outcome of Board Meeting": return "Board Meeting Outcome"
    if c.strip().startswith("Corp"): return f"Corporate Action-{s}"
    return f"Announcement under Regulation 30 (LODR)-{s}" if s and s != "General" else (t[:120] or "General")
if __name__ == "__main__":
    import json, glob, collections, sys
    N = collections.Counter(); ok = collections.Counter(); W = collections.defaultdict(collections.Counter); P = collections.Counter(); vg = collections.Counter(); ex = collections.defaultdict(list)
    for f in sorted(glob.glob("store/ann_all/2026-1[012].jsonl")):
        for l in open(f):
            r = json.loads(l); h = r["head"]; h = h.split(f"- {r['code']} - ", 1)[-1]; s = r["sub"] or "-"
            t = (r.get("more") or "").strip()
            if not t and h.startswith(("Announcement", "Corporate Action", "Compliances")) and r["sub"]:
                m = re.match(r"(?:Announcement under Regulation 30 \(LODR\)|Corporate Action|Compliances)\s?-\s?(?:[A-Za-z ]{0,30})?" + re.sub(r"[^A-Za-z0-9]+", r"[^A-Za-z0-9]+", r["sub"].strip(" )")) + r"\)?(?: ?- ?(?:Intimation|Outcome|Updates?|Others?))?\s*(?:\(Revised\))?", h, re.I); t = h[m.end():].strip() if m else ""
            if not t: N["no separate text"] += 1; continue
            c, k = kind(t); N[s] += 1; P[k] += 1
            if not k: vg[s] += 1; continue
            g = k == s or (k, s) in (("Dividend", "Dividend Updates"),) or s.startswith(k); ok[s] += g
            if not g: W[s][k] += 1; len(ex[s, k]) < 9 and ex[s, k].append(t[:150])
    print("with text", sum(N.values()) - N["no separate text"], "without", N["no separate text"])
    for s, n in N.most_common(24):
        if s == "no separate text": continue
        print(f"{n:5d} {s[:42]:42s} right {ok[s]/max(1,n-vg[s]):4.0%} vague {vg[s]/n:4.0%} taken for", dict(W[s].most_common(4)))
    for k in [tuple(x.split("|")) for x in sys.argv[1:]]: print(k, ex.get(k))
