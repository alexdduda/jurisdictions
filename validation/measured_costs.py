"""The public-good verdicts with measured costs of funds, province by province.

Costs come from validation/cost_of_funds.py (income_shifting_mix): each level
raises a dollar with its own mix of personal, sales and corporate taxes; when a
province raises a rate, part of the response moves to other provinces (where
people leaving it went, 2015-2025) and is taxed there; Ottawa's own extra cost
comes from the same case. On the ten real provinces (as validation/provinces_run.py)
each province gets its own true cost and the cost it acts on (its own revenue
only). Same sampled worlds and seeds as the main run.

Runs, in order:
  provinces:measured                the best estimate
  regions:measured                  16 equal regions, Canada-weighted average costs
  provinces:measured_federal_range  Ottawa's cost as in the main run (0.2 to 1.9)
  provinces:measured_true_only      provinces act on the true cost
  provinces:measured_alberta        moved income all goes to Alberta
  provinces:measured_average        moved income spread like the other provinces' incomes
  provinces:dist                    personal tax over the CRA income distribution, elasticity by bracket
                                    (PBO's schedule or Finance's; income_shifting_distribution)
  provinces:dist_pbo, dist_finance  one schedule each
  provinces:dist_federal_range      the same with Ottawa's cost as in the main run
  provinces:dist_true_only          provinces act on the true cost
  provinces:dist_no_equalization    provinces act on their own revenue, ignoring equalization

    python3 validation/measured_costs.py      # writes validation/measured_costs.json; resumes
"""
import json
import random
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "validation"))
from calibrate_mobility import provinces_ranges  # noqa: E402
from tiebout.config import DEFAULT_WORLD  # noqa: E402
from tiebout.optimize import make_pool  # noqa: E402
from tiebout.uncertainty import analyse_domain, canada_ranges  # noqa: E402

OUT = ROOT / "validation" / "measured_costs.json"
AREAS = ("schools", "environment", "transit", "health")
RUNS = [("provinces", "measured"), ("regions", "measured"), ("provinces", "measured_federal_range"),
        ("provinces", "measured_true_only"), ("provinces", "measured_alberta"), ("provinces", "measured_average"),
        ("provinces", "dist"), ("provinces", "dist_pbo"), ("provinces", "dist_finance"), ("provinces", "dist_federal_range"),
        ("provinces", "dist_true_only"), ("provinces", "dist_no_equalization")]


def keep(r: dict) -> dict:
    return {"robust": r["robust"]["policy"], "mode": r["robust"]["mode"], "gain_captured": round(r["robust"]["gain_captured"], 3),
            "win_share": r["win_share"], "best_per_mode": {m: round(f["gain_captured"], 3) for m, f in r["best_per_mode"].items()}}


def main() -> dict:
    saved = json.loads((ROOT / "results" / "uncertainty_canada.json").read_text())
    out = json.loads(OUT.read_text()) if OUT.exists() else {}
    with make_pool() as pool:
        for geo, view in RUNS:
            key = f"{geo}:{view}"
            base = replace(DEFAULT_WORLD, province_profile="canada", geography="provinces") if geo == "provinces" else DEFAULT_WORLD
            rs = provinces_ranges() if geo == "provinces" else canada_ranges()
            del rs["public_good_world"]["overhead_log_ratio"]
            rs["public_good_world"][f"cost_case_{view}"] = (0.0, 1.0)
            for a in AREAS:
                if a in out.get(key, {}):
                    continue
                r = analyse_domain(pool, base, DEFAULT_WORLD.domain(a), saved["draws"], saved["seeds"],
                                   random.Random(f"20261008:{a}"), lambda *_: None, rs)
                out.setdefault(key, {})[a] = keep(r)
                OUT.write_text(json.dumps(out, indent=2))
                print(key, a, out[key][a]["robust"], out[key][a]["gain_captured"], flush=True)
    return out


if __name__ == "__main__":
    main()
