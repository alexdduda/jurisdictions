"""Where people go when they leave a province: shares by destination.

Statistics Canada table 17-10-0045-01 (estimates of interprovincial migrants by
province or territory of origin and destination, quarterly), downloaded to
data/raw/migration/17100045-eng.zip through the Web Data Service. Summed over
the last ten years of quarters (July 2015 to April 2025 reference dates, 40
quarters). Territories are dropped as destinations and the shares renormalised
over the other nine provinces.

Used in validation/cost_of_funds.py as the destination of income that moves
when a province raises its tax rate. This counts people, not income: high
earners and income that is only reported elsewhere may go to different places.

    python3 -I data/scripts/interprovincial_migration.py   # writes data/migration_destinations.json
"""
import csv
import io
import json
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ZIP = ROOT / "data" / "raw" / "migration" / "17100045-eng.zip"
OUT = ROOT / "data" / "migration_destinations.json"
PROVINCES = ["Newfoundland and Labrador", "Prince Edward Island", "Nova Scotia", "New Brunswick", "Quebec", "Ontario",
             "Manitoba", "Saskatchewan", "Alberta", "British Columbia"]
FIRST, LAST = "2015-07", "2025-04"


def main() -> dict:
    flow, quarters = defaultdict(int), set()
    with zipfile.ZipFile(ZIP) as z:
        for row in csv.DictReader(io.TextIOWrapper(z.open("17100045.csv"), encoding="utf-8-sig")):
            if not FIRST <= row["REF_DATE"] <= LAST or not row["VALUE"]:
                continue
            o = row["GEO"].removesuffix(", province of origin")
            d = row["Geography, province of destination"].removesuffix(", province of destination")
            if o in PROVINCES and d in PROVINCES and o != d:
                flow[(o, d)] += int(float(row["VALUE"]))
                quarters.add(row["REF_DATE"])
    out = {"source": "Statistics Canada 17-10-0045-01", "quarters": len(quarters), "from": FIRST, "to": LAST,
           "leavers": {}, "shares": {}}
    for o in PROVINCES:
        total = sum(flow[(o, d)] for d in PROVINCES if d != o)
        out["leavers"][o] = total
        out["shares"][o] = {d: round(flow[(o, d)] / total, 4) for d in PROVINCES if d != o}
    OUT.write_text(json.dumps(out, indent=2))
    for o in PROVINCES:
        top = sorted(out["shares"][o].items(), key=lambda t: -t[1])[:3]
        print(f"{o}: {out['leavers'][o]} leavers; " + ", ".join(f"{d} {s:.0%}" for d, s in top))
    return out


if __name__ == "__main__":
    main()
