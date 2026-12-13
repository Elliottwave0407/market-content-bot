"""Benchmark for the result-reaction replay: python3 scripts/site_index_data.py OUT.json
Writes {"name":"Nifty 500","t":[dates],"c":[closes]} from store/indices (daily index files). Facts only."""
import sys, gzip, csv, glob, json
rows = {}
for f in sorted(glob.glob('store/indices/[0-9]*.csv.gz')):
    for r in csv.reader(gzip.open(f, 'rt')):
        if len(r) > 5 and r[1] == 'Nifty 500':
            try: rows[r[0]] = float(r[5])
            except ValueError: pass
d = sorted(rows)
json.dump({'name': 'Nifty 500', 't': d, 'c': [rows[x] for x in d]}, open(sys.argv[1], 'w'), separators=(',', ':'))
print('benchmark rows', len(d), d[0] if d else '', d[-1] if d else '')
