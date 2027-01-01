"""Cuts a PDF down to the pages with a balance sheet, in a process of its own (2 Jan 2027: a broken PDF crashed the PDF library and with it a whole run of bse_balance_hist). stdin = PDF, stdout = one line [cut, has] and, if cut, the smaller PDF."""
import sys, json
def trim(content):
    import fitz
    d = fitz.open(stream=content, filetype="pdf"); T = [d[i].get_text().lower() for i in range(d.page_count)]
    scanned = [i for i, t in enumerate(T) if len(t.strip()) < 80]
    hit = [i for i, t in enumerate(T) if "total assets" in t or ("equity and liabilit" in t and "asset" in t) or "assets and liabilities" in t and sum(c.isdigit() for c in t) > 200]
    if not hit: return content, False, bool(scanned)
    if scanned and len(scanned) > 1 or d.page_count <= 4: return content, False, True
    keep = sorted({j for i in hit[:6] for j in (i, i + 1) if j < d.page_count})
    if len(keep) >= d.page_count: return content, False, True
    o = fitz.open()
    for i in keep: o.insert_pdf(d, from_page=i, to_page=i)
    return o.tobytes(), True, True
if __name__ == "__main__":
    import os
    fd = os.dup(1); os.dup2(2, 1)      # the library prints its warnings to stdout: keep them out of the answer
    c, cut, has = trim(sys.stdin.buffer.read()); w = os.fdopen(fd, "wb"); w.write(json.dumps([cut, has]).encode() + b"\n" + (c if cut else b"")); w.flush()
