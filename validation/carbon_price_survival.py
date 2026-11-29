"""How long do real carbon prices last? A complete frame instead of hand-picked cases.

Frame: every compliance carbon price the World Bank's Carbon Pricing Dashboard
lists as implemented or abolished (data/carbon_prices/instruments.psv, read
from its instrument table on 29 November 2026: 103 rows, 55 carbon taxes, 13
abolished). The dashboard may miss some ended prices, "carbon tax" includes
upstream and industrial taxes households never see, and many places listed
don't hold competitive elections, so this bounds the political layer rather
than testing it cleanly. ENDINGS below classifies the 13 (sources in VERIFICATION.md).

    python3 validation/carbon_price_survival.py   # writes validation/carbon_price_survival.json
"""

import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOW = 2026
CANADA = ("Alberta", "BC ", "Canada", "New Brunswick", "Newfoundland", "Northwest", "Nova Scotia", "Ontario",
          "Prince Edward", "Quebec", "Saskatchewan")
ENDINGS = {
    "Alberta SGER": "replaced", "Alberta CCIR": "replaced", "New Brunswick carbon tax": "replaced",
    "Newfoundland and Labrador carbon tax": "replaced", "Prince Edward Island carbon tax": "replaced",
    "Baja California carbon tax": "court",
    "Alberta carbon tax": "new government that pledged repeal", "Ontario CaT": "new government that pledged repeal",
    "Australia CPM": "new government that pledged repeal",
    "Canada federal fuel charge": "governing party withdrew it", "BC carbon tax": "governing party withdrew it",
    "Northwest Territories carbon tax": "governing party withdrew it", "Saskatchewan OBPS": "governing party withdrew it",
}


def wilson(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n
    m, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, m - h), 3), round(min(1.0, m + h), 3)]


def survival(rows, horizon):
    """Kaplan-Meier share still in force after `horizon` years; a replaced price leaves the sample when replaced."""
    s = 1.0
    for t in range(1, horizon + 1):
        dur = lambda r: (r["end"] or NOW) - r["start"]
        at_risk = sum(dur(r) >= t for r in rows)
        ended = sum(r["ended"] and dur(r) == t for r in rows)
        s *= 1 - ended / at_risk if at_risk else 1
    return round(s, 3)


def main():
    rows = []
    for r in csv.DictReader((ROOT / "data/carbon_prices/instruments.psv").open(), delimiter="|"):
        end = int(r["end"]) if r["end"] else None
        rows.append({**r, "start": int(r["start"]), "end": end, "canada": r["name"].startswith(CANADA),
                     "ended": end is not None and ENDINGS[r["name"]] != "replaced"})
    assert {r["name"] for r in rows if r["end"]} == set(ENDINGS)
    groups = {"all prices": rows, "carbon taxes": [r for r in rows if r["type"] == "tax"],
              "carbon taxes outside Canada": [r for r in rows if r["type"] == "tax" and not r["canada"]],
              "carbon taxes in Canada": [r for r in rows if r["type"] == "tax" and r["canada"]],
              "national carbon taxes outside Canada": [r for r in rows if r["type"] == "tax" and not r["canada"] and r["scope"] == "N"]}
    out = {"rows": len(rows), "abolished": len(ENDINGS), "endings": {}, "groups": {}}
    for n, why in ENDINGS.items():
        out["endings"].setdefault(why, []).append(n)
    for g, rs in groups.items():
        k, old = sum(r["ended"] for r in rs), [r for r in rs if NOW - r["start"] >= 5
                                                  and (r["ended"] or (r["end"] or NOW) - r["start"] >= 5)]
        lasted = [r for r in old if not (r["ended"] and r["end"] - r["start"] < 5)]
        out["groups"][g] = {"n": len(rs), "ended_not_replaced": k, "years_in_force": sum((r["end"] or NOW) - r["start"] for r in rs),
                            "survive_5y": survival(rs, 5), "survive_10y": survival(rs, 10),
                            "started_5y_ago_or_more": len(old), "lasted_5y": len(lasted), "lasted_5y_ci": wilson(len(lasted), len(old))}
    au = json.loads((ROOT / "validation/australia_politics.json").read_text())["rules"]["price 1.2"]
    out["layer_survives_one_election"] = au["survives_one_election_if_adopted"]
    (ROOT / "validation/carbon_price_survival.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    main()
