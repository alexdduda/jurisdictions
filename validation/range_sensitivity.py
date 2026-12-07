"""Do the verdicts survive wider cost-of-funds ranges and measured commuting?

Reruns the public-good areas on the main run's sampled worlds (same draws and
seeds) with one range changed at a time:

  like_for_like  provincial/federal cost ratio with sales and corporate taxes,
                 each level raising the same tax (validation/cost_of_funds.py)
  own_mix        the same, each level raising money with its own mix of taxes
  commuting      transit only: benefit carried across provincial lines 0 to 2%,
                 bounding the measured share of commuters who work in another
                 province (data/commuting.json), instead of 0 to 10%

  social_only    income that moves between provinces costs Canada only the
                 difference in tax rates (validation/cost_of_funds.py, income_shifting)
  both_views     the same, and provinces choose levels by what they see: their own
                 revenue, with moved income lost and Ottawa's losses ignored
  all_lost       every dollar moved counted as lost to Canada, for comparison
  *_joint        the same with Ottawa's own cost taken from the same computed case
                 (0.06 to 0.62 extra) instead of drawn from 0.2 to 1.9: the highest
                 ratios come from cases where Ottawa's cost is lowest
  *_avgdest      as *_joint, with moved income going only to the average of the
                 other provinces, never all to Alberta
  social_only_avg  social_only with moved income going only to the average of the others
  equal          control: both levels cost the same, Ottawa's cost as in the main run
  equal_joint    control: both cost the same, at Ottawa's computed cost
  *_province     the same three with one province's cost drawn for the whole
                 country, a stress test: the model has one provincial cost

    python3 validation/range_sensitivity.py [variant[:area] ...]   # writes validation/range_sensitivity.json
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

VIEWS = ("social_only", "both_views", "all_lost")
SHIFTING = VIEWS + ("social_only_joint", "both_views_joint", "social_only_avgdest", "both_views_avgdest", "equal", "equal_joint", "social_only_avg") + tuple(v + "_province" for v in VIEWS)
OUT = ROOT / "validation" / "range_sensitivity.json"


def main(only=None):
    saved = json.loads((ROOT / "results/uncertainty_canada.json").read_text())
    cof = json.loads((ROOT / "validation/cost_of_funds.json").read_text())["all_taxes"]
    out = {"baseline": {}, "variants": {}}
    runs = [("baseline_check", ["transit"])] + [(v, ["schools", "environment", "transit", "health"]) for v in ("like_for_like", "own_mix")] + [("commuting", ["transit"])] + [(v, ["schools", "environment", "transit", "health"]) for v in SHIFTING]
    keep = lambda r: {"robust": r["robust"]["policy"], "mode": r["robust"]["mode"], "gain_captured": round(r["robust"]["gain_captured"], 3),
                      "win_share": r["win_share"], "best_per_mode": {m: round(f["gain_captured"], 3) for m, f in r["best_per_mode"].items()}}
    for k, d in saved["domains"].items():
        out["baseline"][k] = keep(d)
    # "variant:area" runs one area of a variant.
    if only:
        pick = {}
        for o in only:
            v, _, a = o.partition(":")
            pick.setdefault(v, set()).add(a)
        runs = [(v, [a for a in areas if "" in pick[v] or a in pick[v]]) for v, areas in runs if v in pick]
    if OUT.exists() and only:
        out = json.loads(OUT.read_text())
    with make_pool() as pool:
        for v, areas in runs:
            rs = canada_ranges()
            if v in cof:
                out["variants"].setdefault(v, {})["ratio_range"] = [cof[v]["min"], cof[v]["max"]]
                rs["public_good_world"]["overhead_log_ratio"] = (math.log(cof[v]["min"]), math.log(cof[v]["max"]))
            if v in SHIFTING:
                del rs["public_good_world"]["overhead_log_ratio"]
                rs["public_good_world"][f"cost_case_{v}"] = (0.0, 1.0)
            if v == "commuting":
                rs["domains"]["transit"]["spillover"] = (0.0, 0.02)
            for a in areas:
                d = DEFAULT_WORLD.domain(a)
                r = analyse_domain(pool, DEFAULT_WORLD, d, saved["draws"], saved["seeds"], random.Random(f"20261008:{a}"), lambda *_: None, rs)
                out["variants"].setdefault(v, {})[a] = keep(r)
                OUT.write_text(json.dumps(out, indent=2))
                print(v, a, out["variants"][v][a]["robust"], out["variants"][v][a]["gain_captured"], "was", out["baseline"][a]["robust"], out["baseline"][a]["gain_captured"], flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or None)
