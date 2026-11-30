"""Do the verdicts survive wider cost-of-funds ranges and measured commuting?

Reruns the public-good areas on the main run's sampled worlds (same draws and
seeds) with one range changed at a time:

  like_for_like  provincial/federal cost ratio with sales and corporate taxes,
                 each level raising the same tax (validation/cost_of_funds.py)
  own_mix        the same, each level raising money with its own mix of taxes
  commuting      transit only: benefit carried across provincial lines 0 to 2%,
                 bounding the measured share of commuters who work in another
                 province (data/commuting.json), instead of 0 to 10%

    python3 validation/range_sensitivity.py   # writes validation/range_sensitivity.json
"""
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tiebout.config import DEFAULT_WORLD  # noqa: E402
from tiebout.optimize import make_pool  # noqa: E402
from tiebout.uncertainty import analyse_domain, canada_ranges  # noqa: E402

OUT = ROOT / "validation" / "range_sensitivity.json"


def main():
    saved = json.loads((ROOT / "results/uncertainty_canada.json").read_text())
    cof = json.loads((ROOT / "validation/cost_of_funds.json").read_text())["all_taxes"]
    out = {"baseline": {}, "variants": {}}
    runs = [("baseline_check", ["transit"])] + [(v, ["schools", "environment", "transit", "health"]) for v in ("like_for_like", "own_mix")] + [("commuting", ["transit"])]
    keep = lambda r: {"robust": r["robust"]["policy"], "mode": r["robust"]["mode"], "gain_captured": round(r["robust"]["gain_captured"], 3),
                      "win_share": r["win_share"], "best_per_mode": {m: round(f["gain_captured"], 3) for m, f in r["best_per_mode"].items()}}
    for k, d in saved["domains"].items():
        out["baseline"][k] = keep(d)
    with make_pool() as pool:
        for v, areas in runs:
            rs = canada_ranges()
            if v in cof:
                out["variants"].setdefault(v, {})["ratio_range"] = [cof[v]["min"], cof[v]["max"]]
                rs["public_good_world"]["overhead_log_ratio"] = (math.log(cof[v]["min"]), math.log(cof[v]["max"]))
            if v == "commuting":
                rs["domains"]["transit"]["spillover"] = (0.0, 0.02)
            for a in areas:
                d = DEFAULT_WORLD.domain(a)
                r = analyse_domain(pool, DEFAULT_WORLD, d, saved["draws"], saved["seeds"], random.Random(f"20261008:{a}"), lambda *_: None, rs)
                out["variants"].setdefault(v, {})[a] = keep(r)
                OUT.write_text(json.dumps(out, indent=2))
                print(v, a, out["variants"][v][a]["robust"], out["variants"][v][a]["gain_captured"], "was", out["baseline"][a]["robust"], out["baseline"][a]["gain_captured"], flush=True)


if __name__ == "__main__":
    main()
