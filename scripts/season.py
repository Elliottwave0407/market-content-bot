"""Results-season calendar (IST). Indian quarterly results come from the 20th of the first month after a quarter ends to the middle of the next month
(Q2: 15 Oct - 15 Nov, Q3: 15 Jan - 15 Feb, Q4: 15 Apr - 15 May, Q1: 15 Jul - 15 Aug); a few days of margin are added. Outside it, results are rare.
Used to share the free Gemini quota: during the peak the result-card lane keeps its keys; outside it the other jobs (presentation vision, audits) may use all keys."""
import time

def is_peak(now=None):
    t = time.gmtime((now or time.time()) + 19800)
    m, d = t.tm_mon, t.tm_mday
    # 1 Jan 2027 (Mayank, and 6 seasons of filing dates agree): only 1 to 5% of a quarter's results come before the 20th of the first month, so the quiet window runs to the 19th.
    first = m in (1, 7, 10) and d >= 20 or m == 4 and d >= 20
    second = m in (2, 8, 11) and d <= 20 or m == 5      # March quarter: 60% of results come in the last ten days of May
    return bool(first or second)

def phase(now=None):
    return "peak" if is_peak(now) else "quiet"

if __name__ == "__main__":
    print(phase())
