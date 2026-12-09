"""Unified sector + sub-sector for every company: store/sector_map/sector_unified.json
{code: {name, isin, symbol, sector, subsector, sector_src}}
sector = NSE macro sector when NSE lists the company (sector_src 'nse'); otherwise Yahoo's industry mapped onto the same NSE sector names via YF2NSE (sector_src 'yahoo-mapped').
subsector = Yahoo industry where known (else None). Read-only on sector_map.json; unmapped companies keep sector None (never guessed).
Usage: python3 scripts/sector_unify.py   (prints counts)"""
import json, os, sys
from collections import Counter
YF2NSE = {
 # Basic Materials
 "Specialty Chemicals":"Chemicals","Chemicals":"Chemicals","Agricultural Inputs":"Chemicals",
 "Steel":"Metals & Mining","Aluminum":"Metals & Mining","Other Industrial Metals & Mining":"Metals & Mining","Copper":"Metals & Mining",
 "Other Precious Metals & Mining":"Metals & Mining","Coking Coal":"Metals & Mining","Gold":"Metals & Mining",
 "Building Materials":"Construction Materials","Paper & Paper Products":"Forest Materials","Lumber & Wood Production":"Forest Materials",
 # Communication
 "Entertainment":"Media Entertainment & Publication","Advertising Agencies":"Media Entertainment & Publication","Broadcasting":"Media Entertainment & Publication",
 "Publishing":"Media Entertainment & Publication","Electronic Gaming & Multimedia":"Media Entertainment & Publication",
 "Telecom Services":"Telecommunication","Internet Content & Information":"Consumer Services",
 # Consumer Cyclical
 "Textile Manufacturing":"Textiles","Apparel Manufacturing":"Textiles","Auto Parts":"Automobile and Auto Components","Auto Manufacturers":"Automobile and Auto Components",
 "Auto & Truck Dealerships":"Automobile and Auto Components","Packaging & Containers":"Forest Materials","Luxury Goods":"Consumer Durables",
 "Furnishings, Fixtures & Appliances":"Consumer Durables","Footwear & Accessories":"Consumer Durables","Consumer Electronics":"Consumer Durables",
 "Lodging":"Consumer Services","Travel Services":"Consumer Services","Restaurants":"Consumer Services","Leisure":"Consumer Services","Apparel Retail":"Consumer Services",
 "Internet Retail":"Consumer Services","Department Stores":"Consumer Services","Specialty Retail":"Consumer Services","Resorts & Casinos":"Consumer Services",
 "Personal Services":"Consumer Services","Home Improvement Retail":"Consumer Services","Residential Construction":"Realty",
 # Consumer Defensive
 "Packaged Foods":"Fast Moving Consumer Goods","Farm Products":"Fast Moving Consumer Goods","Confectioners":"Fast Moving Consumer Goods","Food Distribution":"Fast Moving Consumer Goods",
 "Household & Personal Products":"Fast Moving Consumer Goods","Beverages - Wineries & Distilleries":"Fast Moving Consumer Goods","Beverages - Non-Alcoholic":"Fast Moving Consumer Goods",
 "Tobacco":"Fast Moving Consumer Goods","Beverages - Brewers":"Fast Moving Consumer Goods","Grocery Stores":"Consumer Services","Discount Stores":"Consumer Services",
 "Education & Training Services":"Consumer Services",
 # Energy
 "Oil & Gas Refining & Marketing":"Oil Gas & Consumable Fuels","Oil & Gas Equipment & Services":"Oil Gas & Consumable Fuels","Thermal Coal":"Oil Gas & Consumable Fuels",
 "Oil & Gas E&P":"Oil Gas & Consumable Fuels","Oil & Gas Midstream":"Oil Gas & Consumable Fuels","Oil & Gas Drilling":"Oil Gas & Consumable Fuels",
 # Financial
 "Capital Markets":"Financial Services","Credit Services":"Financial Services","Asset Management":"Financial Services","Shell Companies":"Financial Services",
 "Mortgage Finance":"Financial Services","Banks - Regional":"Financial Services","Financial Conglomerates":"Financial Services","Financial Data & Stock Exchanges":"Financial Services",
 "Insurance Brokers":"Financial Services","Insurance - Property & Casualty":"Financial Services",
 # Healthcare
 "Drug Manufacturers - Specialty & Generic":"Healthcare","Medical Care Facilities":"Healthcare","Biotechnology":"Healthcare","Diagnostics & Research":"Healthcare",
 "Medical Instruments & Supplies":"Healthcare","Medical Distribution":"Healthcare","Drug Manufacturers - General":"Healthcare","Medical Devices":"Healthcare",
 "Pharmaceutical Retailers":"Healthcare","Health Information Services":"Healthcare","Healthcare Plans":"Healthcare",
 # Industrials
 "Engineering & Construction":"Construction","Infrastructure Operations":"Construction","Farm & Heavy Construction Machinery":"Capital Goods",
 "Specialty Industrial Machinery":"Capital Goods","Electrical Equipment & Parts":"Capital Goods","Metal Fabrication":"Capital Goods","Building Products & Equipment":"Capital Goods",
 "Tools & Accessories":"Capital Goods","Aerospace & Defense":"Capital Goods","Industrial Distribution":"Capital Goods","Pollution & Treatment Controls":"Capital Goods",
 "Conglomerates":"Diversified","Specialty Business Services":"Services","Consulting Services":"Services","Staffing & Employment Services":"Services",
 "Rental & Leasing Services":"Services","Business Equipment & Supplies":"Services","Security & Protection Services":"Services","Waste Management":"Services",
 "Integrated Freight & Logistics":"Services","Railroads":"Services","Trucking":"Services","Marine Shipping":"Services","Airports & Air Services":"Services","Airlines":"Services",
 # Real Estate
 "Real Estate - Development":"Realty","Real Estate Services":"Realty","Real Estate - Diversified":"Realty",
 # Technology
 "Information Technology Services":"Information Technology","Software - Application":"Information Technology","Software - Infrastructure":"Information Technology",
 "Communication Equipment":"Information Technology","Electronics & Computer Distribution":"Information Technology","Computer Hardware":"Information Technology",
 "Electronic Components":"Capital Goods","Scientific & Technical Instruments":"Capital Goods","Semiconductors":"Information Technology","Semiconductor Equipment & Materials":"Information Technology",
 "Solar":"Power",
 # Utilities
 "Utilities - Renewable":"Power","Utilities - Regulated Electric":"Power","Utilities - Independent Power Producers":"Power","Utilities - Regulated Gas":"Utilities","Utilities - Regulated Water":"Utilities",
}
def main():
    s = json.load(open("store/sector_map/sector_map.json")); x = s.get("companies", s); out = {}
    cnt = Counter(); miss = Counter()
    try: FILL = json.load(open("store/sector_map/sector_fill.json"))      # classified from the company's own business description (scripts/sector_fill.py); only 'described' answers
    except Exception: FILL = {}
    for c, r in x.items():
        sec = sub = src = None
        if r.get("nse_sector"): sec, src = r["nse_sector"], "nse"
        yi = r.get("yf_industry")
        if yi:
            sub = yi
            if not sec:
                sec = YF2NSE.get(yi)
                if sec: src = "yahoo-mapped"
                else: miss[yi] += 1
        f = FILL.get(r.get("isin"))
        if not sec and f and f.get("src") == "described" and f.get("sector"): sec, sub, src = f["sector"], (sub or f.get("subsector")), "described"
        out[c] = {"name": r.get("name"), "isin": r.get("isin"), "symbol": r.get("symbol") or r.get("nse_symbol"), "sector": sec, "subsector": sub, "sector_src": src}
        cnt[src] += 1
    old = 0
    if os.path.exists("store/sector_map/sector_unified.json"): old = len(json.load(open("store/sector_map/sector_unified.json")))
    if old and len(out) < old: sys.exit("refusing to shrink")
    tmp = "store/sector_map/sector_unified.json.tmp"; json.dump(out, open(tmp, "w"), separators=(",", ":")); os.replace(tmp, "store/sector_map/sector_unified.json")
    print("companies", len(out), dict(cnt)); print("unmapped yahoo industries", dict(miss))
    print("sectors", Counter(v["sector"] for v in out.values()).most_common())
main()
