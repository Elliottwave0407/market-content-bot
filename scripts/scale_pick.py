"""Choose between several filings for the same company and period.
Some companies file the same result twice in different units (rupees in lakh and in crore), or file one sheet in the wrong unit.
Rules (a period with a single candidate is never touched by rule 1):
 1. Candidates of the same basis (consolidated or standalone): drop those whose revenue is 8x or more away from that company's median revenue on that basis, if another candidate fits.
 2. Consolidated revenue is normally at least the standalone revenue. If the preferred consolidated figure is under one eighth of the standalone figure, that consolidated sheet is in a wrong unit: use the standalone one.
The caller supplies its own preference order (consolidated first, then latest filed) through best()."""
import statistics, collections

def ref_of(revs):
    v = [x for x in revs if x and x > 0]
    return statistics.median(v) if v else None

def fits(rev, ref, band=8.0):
    if ref is None or not rev or rev <= 0: return True
    return ref / band <= rev <= ref * band

def resolve(by_key, rev_of, is_cons, best):
    """by_key: {(isin, period): [candidate, ...]}. rev_of(c) -> revenue; is_cons(c) -> bool; best(list) -> preferred candidate. Returns {key: candidate}."""
    refs = collections.defaultdict(list)
    for k, L in by_key.items():
        for c in L: refs[(k[0], is_cons(c))].append(rev_of(c))
    refs = {x: ref_of(v) for x, v in refs.items()}
    out = {}
    for k, L in by_key.items():
        keep = []
        for b in (True, False):
            g = [c for c in L if is_cons(c) == b]
            if len(g) >= 2 and refs.get((k[0], b)) is not None:
                ok = [c for c in g if fits(rev_of(c), refs[(k[0], b)])]
                g = ok or g
            keep += g
        pick = best(keep)
        if is_cons(pick):
            st = [c for c in keep if not is_cons(c) and rev_of(c)]
            if st and rev_of(pick) is not None and rev_of(pick) > 0 and rev_of(pick) * 8 < max(rev_of(c) for c in st): pick = best(st)
        out[k] = pick
    return out
