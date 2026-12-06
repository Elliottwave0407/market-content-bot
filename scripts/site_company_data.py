"""Company page data for the site: python3 scripts/site_company_data.py PAGES_DIR OUT_DIR
PAGES_DIR = output of scripts/company_pages.py (one JSON per ISIN). Writes OUT_DIR/companies.json (search list) and OUT_DIR/data/<ISIN>.json.
Facts only: no verdict tier, tags, scores or ratings are copied. Nothing is typed in by hand; every number comes from the stores."""
import sys, os, json, glob, datetime
PG, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT + '/data', exist_ok=True)
sec = {}
try:
    for c, v in json.load(open('store/sector_map/sector_unified.json')).items():
        if v.get('isin'): sec[v['isin']] = (v.get('sector') or '', v.get('subsector') or '')
except Exception: pass
today = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d')
idx = []
for f in sorted(glob.glob(PG + '/IN*.json')):
    P = json.load(open(f))
    if not isinstance(P, dict) or not P.get('quarters'): continue
    C = P.get('completeness') or {}; A = P.get('annual_report') or {}; CL = P.get('claims') or {}
    s, ss = sec.get(P['isin'], ('', ''))
    complete = int(not C.get('missing') and (C.get('concalls_read') or 0) > 0 and bool(A.get('fy')))
    d = {'isin': P['isin'], 'sym': P.get('sym'), 'name': P.get('name'), 'scrip': P.get('scrip'), 'mcap': P.get('mcap_cr'),
         'sector': s, 'sub': ss, 'asof': today,
         'q': [{k: x.get(k) for k in ('q', 'revenue', 'ebitda', 'pat', 'margin_pct')} for x in P['quarters']],
         'cov': {'expected': C.get('expected') or [], 'held': C.get('held') or [], 'missing': C.get('missing') or [],
                 'cc_found': C.get('concalls_found'), 'cc_read': C.get('concalls_read'), 'cc_latest': C.get('latest_concall'), 'ar_fy': C.get('annual_report_fy')},
         'claims': {'total': CL.get('total'), 'by': CL.get('by_category') or {}, 'latest': (CL.get('latest_guidance') or [])[-6:]},
         'ar': {k: A.get(k) for k in ('fy', 'business', 'segments', 'order_book_cr', 'dividend_per_share', 'subsidiaries_count', 'employees', 'promoter_holding_pct', 'promoter_pledge_pct')} if A else None}
    json.dump(d, open(f"{OUT}/data/{P['isin']}.json", 'w'), separators=(',', ':'))
    idx.append([P['isin'], P.get('sym') or '', P.get('name') or '', s, round(P.get('mcap_cr') or 0), complete, len(P['quarters'])])
idx.sort(key=lambda r: -r[4])
json.dump({'asof': today, 'n': len(idx), 'rows': idx}, open(OUT + '/companies.json', 'w'), separators=(',', ':'))
print(len(idx), 'companies,', sum(r[5] for r in idx), 'complete')
