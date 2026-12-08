"""Taxable income and tax by income class and province, 2023 tax year (CRA).

Reads the Canada Revenue Agency's Individual Income Tax Return Statistics, 2023
tax year, table 2 ("Tax return line items by income ranges"), one CSV per
province, saved in data/raw/cra_t1_2023/ (not committed):
https://www.canada.ca/content/dam/cra-arc/prog-policy/stats/t1-final-stats/2023-tax-year/tbl2_<pp>.csv

Writes data/income_classes.json: for each province and total-income class, the
number of returns, taxable income assessed (line 59), net federal tax (line 98)
and net provincial tax (line 105), in dollars. Quebec's provincial tax is
collected by Revenu Quebec and shows as about zero here; cost_of_funds.py
computes it from the 2025 schedule instead.

    python3 -I data/scripts/cra_income_classes.py
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "cra_t1_2023"
CODES = {"nl": "Newfoundland and Labrador", "pe": "Prince Edward Island", "ns": "Nova Scotia", "nb": "New Brunswick",
         "qc": "Quebec", "on": "Ontario", "mb": "Manitoba", "sk": "Saskatchewan", "ab": "Alberta", "bc": "British Columbia"}
ITEMS = {"returns": "Total number of returns", "taxable_income": "Taxable income assessed",
         "federal_tax": "Net federal tax", "provincial_tax": "Net provincial or territorial tax"}


def read(code: str) -> dict:
    rows = list(csv.reader((RAW / f"tbl2_{code}.csv").open(encoding="latin-1")))
    header = rows[0]
    classes = [h.split("(")[0].split("/")[0].strip() for h in header[6::2]]
    found = {}
    for r in rows[1:]:
        for key, name in ITEMS.items():
            if r[1].strip() == name:
                vals = [float(x.strip() or 0) for x in r[4:]]
                # Pairs of (number, thousands of dollars); skip the Total pair.
                found[key] = [vals[2 + 2 * i] if key == "returns" else vals[3 + 2 * i] * 1000 for i in range(len(classes))]
    missing = set(ITEMS) - set(found)
    if missing:
        raise SystemExit(f"{code}: missing {missing}")
    return {"classes": classes, **found}


def main() -> None:
    out = {"source": "CRA Individual Income Tax Return Statistics, 2023 tax year, table 2", "provinces": {}}
    for code, name in CODES.items():
        out["provinces"][name] = read(code)
    (ROOT / "data" / "income_classes.json").write_text(json.dumps(out, indent=1))
    for name, d in out["provinces"].items():
        print(f"{name:26s} returns {sum(d['returns']):>12,.0f}  taxable {sum(d['taxable_income'])/1e9:7.1f}B"
              f"  federal {sum(d['federal_tax'])/1e9:6.1f}B  provincial {sum(d['provincial_tax'])/1e9:6.1f}B")


if __name__ == "__main__":
    main()
