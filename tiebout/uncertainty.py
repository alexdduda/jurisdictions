"""Make the conclusions survive not knowing the parameters.

The main study optimises one hand-picked world. Here every uncertain number
gets a plausible *range* instead, and we:

  1. Sample many worlds from those ranges (Latin hypercube, so each range is
     covered evenly).
  2. Score every candidate policy in every sampled world, on the same seeds.
  3. Report how often each mode wins, which single fixed policy does best
     across all worlds (expected regret and 95th-percentile regret), and how
     much is lost by having to commit to one policy without knowing the true
     parameters. That last point also models a centre that can't measure
     spillovers: its level has to work across the whole range.
  4. Rank the parameters by how much knowing them changes the answer.
  5. Check the shortcut of analysing each domain alone, by comparing it with
     joint optimisation of the full world.
"""

import json
import math
import random
import time
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

from .config import DEFAULT_WORLD
from .model import LOCAL, Domain, Policy, World, simulate
from .optimize import Evaluator, candidates, coordinate_descent, make_pool

# "wide": every number guessed, ranges deliberately wide, from a clearly local
# reading of each policy area to a clearly national one.
WIDE = {
    "domains": {
        "schools": {"heterogeneity": (0.10, 0.30), "spillover": (0.00, 0.15), "scale": (0.00, 0.10), "within": (0.05, 0.15)},
        "environment": {"heterogeneity": (0.02, 0.15), "spillover": (0.30, 0.80), "scale": (0.00, 0.10), "within": (0.05, 0.15)},
        "transit": {"heterogeneity": (0.05, 0.20), "spillover": (0.05, 0.35), "scale": (0.10, 0.45), "within": (0.05, 0.15)},
        # Health: no strong prior. Little spills across provinces except infectious
        # disease; national buying of drugs and equipment could save a little.
        "health": {"heterogeneity": (0.02, 0.15), "spillover": (0.00, 0.20), "scale": (0.00, 0.10), "within": (0.05, 0.15)},
        "redistribution": {},
        "climate": {"heterogeneity": (0.02, 0.15), "spillover": (0.3, 0.95), "within": (0.05, 0.15),
                    "abatement_sd": (0.0, 1.0), "abatement_taste_corr": (0.0, 0.9)},
    },
    "public_good_world": {
        "national_overhead": (0.00, 0.35),
        "local_overhead": (0.00, 0.35),
        "move_share": (0.00, 0.50),
        "moving_cost": (0.00, 0.05),
        "congestion": (0.03, 0.20),
    },
    "redistribution_world": {
        "income_sigma": (0.40, 1.00),
        "deadweight": (0.25, 0.80),
        "move_share": (0.00, 0.50),
        "moving_cost": (0.00, 0.05),
        "congestion": (0.03, 0.20),
    },
}


# How far measured inputs moved per decade, the worst step seen across the
# backtest's vintages (1986-95, 1996-2005, 2006-15, 2015-24; validation/backtest.py).
# Used to widen ranges for verdicts dated further ahead.
DECADE_DRIFT = {"schools": 0.20, "environment": 0.27, "transit": 0.12, "income_sigma": 0.08, "emissions_spread": 0.22}


def _widen(r: tuple, frac: float) -> tuple:
    mid = (r[0] + r[1]) / 2
    return (round(max(r[0] - frac * mid, 0.0), 4), round(r[1] + frac * mid, 4))


def canada_ranges(targets: dict | None = None, capacity: dict | None = None,
                  emissions_spread: float = 0.66, horizon_years: float = 0.0) -> dict:
    """Ranges calibrated to Canada where evidence exists; WIDE elsewhere.

    Measured from Statistics Canada (see tiebout/canada.py, data/targets.json):
      heterogeneity  spread of provincial spending on each function, three ways
      income_sigma   market-income Gini, mapped to a log-normal
      mobility and   regions differ in productivity, so people move for jobs.
      productivity   productivity_sd, moving_cost and move_share are calibrated
                     jointly so the model matches two Canadian targets at once:
                     provincial market-income spread 12-19% (11-10-0190) and
                     interprovincial migration 0.3-0.75% a year (17-10-0022)
      within         the 2019 Canadian Election Study puts between-province
                     disagreement at only 8% (schools) to 20% (environment) of
                     within-province disagreement, so within = heterogeneity / rho
                     is about 0.35 to 0.45, more than a 0-1 taste scale can hold;
                     the model's ceiling (0.25 to 0.30, near a uniform spread) is used
    From published estimates (Dahlby and Ferede 2012, 2022):
      overheads      marginal cost of public funds minus one. Federal: 1.02
                     (corporate tax) to 1.86 (personal income tax), 2021.
                     Provincial personal income tax: 0.44 to 2.81 across
                     provinces, 2006. No systematic ordering between levels, so
                     national is sampled over its range (down to 0.2 to allow a
                     cheaper marginal tax mix; sales taxes cost least in these
                     studies but no federal figure is published) and the
                     provincial/federal ratio is log-uniform on 1/4 to 4:
                     symmetric, so neither level is cheaper on average, and wide
                     enough to cover the published 0.24 to 2.75.
                     Earlier versions excluded the cited federal estimate (found
                     by audit), then sampled the two independently over ranges of
                     different widths, which made provincial money 40% dearer on
                     average without evidence.
      fiscal capacity  richer provinces spend more per person (income elasticity
                     of spending 0.41 schools, 0.32 environment, 0.05 transit,
                     validation/migration_and_capacity.py); halved for p squared
      deadweight     0.4 to 0.9 gives a marginal cost of funds of about 1.3 to 2.2
                     at a 30% tax rate
    Not calibrated (no Canadian data): spillover, scale, congestion, and for
    transit the city-countryside taste gap and commuting spillover.

    The arguments replace the measured inputs, so the same calibration can be
    rebuilt from older data (validation/backtest.py): `targets` in the shape of
    data/targets.json, `capacity` in the shape of the fiscal_capacity block of
    validation/migration_and_capacity.json, and the log sd of emissions per
    person across provinces.
    """
    root = Path(__file__).resolve().parent.parent
    if targets is None:
        targets = json.loads((root / "data" / "targets.json").read_text())
    # Fiscal capacity: income elasticity of provincial spending (validation test 3),
    # halved because spending is the model's cost, p squared. Spread +/- 25% for
    # year-to-year variation in the estimate.
    if capacity is None:
        capacity = json.loads((root / "validation" / "migration_and_capacity.json").read_text())["fiscal_capacity"]
    het = {k: tuple(v["heterogeneity_range"]) for k, v in targets["disagreement"].items()}
    sigma = targets["inequality"]["income_sigma"]
    domains = {name: dict(r) for name, r in WIDE["domains"].items()}
    for name in ("schools", "environment", "transit", "health"):
        if name not in het or name not in capacity:
            continue  # older or foreign data without this area
        lo, hi = het[name]
        domains[name]["heterogeneity"] = _widen((lo, hi), DECADE_DRIFT.get(name, DECADE_DRIFT["schools"]) * horizon_years / 10) if horizon_years else (lo, hi)
        domains[name]["within"] = (0.25, 0.30)
        e = capacity[name]["income_elasticity"]
        lo_e, hi_e = (min(e), max(e)) if isinstance(e, (tuple, list)) else (e, e)  # a pair: cover both
        domains[name]["capacity_elasticity"] = (round(0.75 * max(lo_e, 0.0) / 2, 4), round(1.25 * max(hi_e, 0.0) / 2, 4))
    # Environment: most provincial environmental spending is waste and wastewater,
    # whose benefits stay home. Spending shares by sub-function are measured; each
    # part's spillover is an assumption (data/scripts/environment_spillover.py).
    # About 10% to 31%, against the guessed 30% to 80% of earlier versions.
    env_sp = root / "data" / "environment_spillover.json"
    if env_sp.exists():
        domains["environment"]["spillover"] = tuple(json.loads(env_sp.read_text())["spillover_range"])
    # Schools: on the same spending question, the 2004-2019 election studies put
    # provinces 0.06 to 0.25 apart in units of within-province disagreement
    # (data/scripts/ces_vintages.py), not just 2019's 0.08. With the highest,
    # within = heterogeneity / rho falls to about 0.10, so the range runs from there
    # to the model's ceiling instead of sitting at the ceiling.
    rho_s = _same_question_rho(root, "schools")
    if rho_s and "schools" in het:
        domains["schools"]["within"] = (round(min(het["schools"][0] / rho_s[1], 0.30), 3), 0.30)
    # Health: the 2019 study didn't ask about health spending, but the 1993-2015
    # studies did (data/scripts/ces_vintages.py). On the same question (2004-2011,
    # federal health spending) provinces sit 0.19 to 0.25 apart in units of
    # within-province disagreement, so within = heterogeneity / rho is 0.09 to
    # 0.14, under the model's ceiling. Spillover is small and unmeasured (patients
    # treated out of province, infectious disease). National purchasing: the
    # provinces' joint drug negotiator (pCPA) reports saving public plans $5.4
    # billion in 2025-26, against $413 billion of health spending in 2025 (CIHI
    # forecast), 1.3%. That is a saving on list prices from buying together, which
    # provinces already do without Ottawa, so it bounds what one national buyer
    # would add: 0 to 1.5% (earlier versions 0 to 10%, unmeasured).
    if "health" in het and "health" in capacity:
        lo, hi = het["health"]
        rho = _health_rho(root)
        domains["health"]["within"] = (round(lo / rho[1], 3), round(hi / rho[0], 3))
        domains["health"]["spillover"] = (0.00, 0.15)
        domains["health"]["scale"] = (0.00, 0.015)
    else:
        domains.pop("health")
    # Transit gets a city level. 72% of Canadians live in a census metropolitan area
    # (World.urban_share). How much more city residents want transit, and how much of
    # it commuters carry between city and suburbs, have no clean Canadian measure:
    # wide ranges here, and threshold maps on both. Transit spillover between
    # provinces is small: 0.65% of workers with a usual workplace work in another
    # province (data/commuting.json); 0 to 10% is kept as a loose bound.
    domains["transit"]["urban_premium"] = (0.10, 0.50)
    # "City" is the whole metropolitan region. Statistics Canada adds a municipality to
    # a census metropolitan area when at least 50% of its workers commute to the core
    # (or 25% of its jobs are held by core residents), so by construction fewer than
    # half of the workers left outside commute in. Commuting between municipalities
    # inside a metro area is handled by the metro-level body and doesn't count here.
    domains["transit"]["metro_spillover"] = (0.00, 0.20)
    # National savings from one transit system, measured (data/scripts/transit_scale.py):
    # across US bus operators (National Transit Database 2023-2024), cost per vehicle
    # revenue hour rises with size, by an elasticity of +0.08 to +0.14 holding the
    # urban area's population fixed, so merging 5 to 10 similar systems would cost
    # 13% to 39% more, not less. This agrees with cost studies that find economies of
    # scale only for small operators (Abrate, Erbetta, Fraquelli and Vannoni,
    # Transport Policy 52, 2016). A national body need not merge operators, so the
    # range is discounted to 10% dearer to 5% cheaper (joint purchasing and
    # planning). Earlier versions sampled 10% to 45%, then 0% to 10%.
    domains["transit"]["scale"] = (-0.10, 0.05)
    domains["transit"]["spillover"] = (0.00, 0.10)
    # Climate (a regulatory good; emitters pay). From the 2019 Canadian Election
    # Study carbon-tax question, between-province spread is 0.235 of within-province
    # spread, so heterogeneity = 0.235 x within (0.25 to 0.30), widened a little.
    # Abatement cost spread is informed by, not fitted to, the log sd of 2024
    # emissions per person across provinces (0.66; ECCC emissions / Statistics
    # Canada population), sampled at half to one and a half times that. Provinces
    # that emit more per person support the carbon tax less (r = -0.82 on logs,
    # p = 0.003, n = 10), sampled 0.6 to 0.9. Spillover is unmeasured: most of the
    # benefit of cutting emissions lands outside the emitting province.
    # Schools: curriculum content, not just spending. How much a single national
    # curriculum would cost minority-language residents, and how much a national
    # system would accommodate them, have no measurement: wide ranges and a map.
    # Minority-language residents move less: Quebec has the lowest interprovincial
    # out-migration (0.35% a year against 0.55% to 1.99% elsewhere, table 17-10-0022),
    # which informs, not fits, a moving-cost multiplier of 1.5 to 4.
    domains["schools"].update({
        "content_weight": (0.0, 0.3), "national_accommodation": (0.0, 0.8), "minority_move_mult": (1.5, 4.0),
    })
    # The 2008 carbon-tax question puts provinces 0.18 apart against 2019's 0.235
    # (data/scripts/ces_vintages.py): the lower bound covers 0.18 x 0.25.
    clim_lo = 0.05
    rho_c = _same_question_rho(root, "climate")
    if rho_c:
        clim_lo = round(min(clim_lo, rho_c[0] * 0.25), 3)
    domains["climate"] = {
        "heterogeneity": (clim_lo, 0.08), "within": (0.25, 0.30), "spillover": (0.60, 0.95),
        "abatement_sd": _widen((round(0.5 * emissions_spread, 2), round(1.5 * emissions_spread, 2)),
                               DECADE_DRIFT["emissions_spread"] * horizon_years / 10),
        "abatement_taste_corr": (0.60, 0.90),
    }
    # Jointly calibrated (validation/README): with people moving for jobs, these keep
    # provincial market-income spread at 12-19% and migration at 0.3-0.75% a year.
    mobility = {"move_share": (0.02, 0.10), "moving_cost": (0.05, 0.08), "productivity_sd": (0.035, 0.07)}
    # Worlds with only a public good have no redistribution, so high earners don't
    # sort and regional incomes spread less for the same productivity gap. They
    # need their own calibration to hit the same 12-19% income spread.
    public_good_mobility = {**mobility, "productivity_sd": (0.09, 0.17)}
    # Provincial/federal ratio of the excess cost of funds. Computed on one basis
    # (validation/cost_of_funds.py: 2025 personal income tax, same formula, social
    # cost): 0.68 to 1.36 across provinces and elasticities, 1.01 to 1.02 for
    # Canada as a whole. Earlier versions sampled 1/4 to 4 from published estimates
    # that mixed years, methods and the provinces' own point of view.
    cof = root / "validation" / "cost_of_funds.json"
    if cof.exists():
        sr = json.loads(cof.read_text())["social_ratio"]
        ratio = (math.log(sr["min"]), math.log(sr["max"]))
    else:
        ratio = (-math.log(4), math.log(4))
    return {
        "domains": domains,
        "public_good_world": {
            "national_overhead": (0.20, 1.90),
            "overhead_log_ratio": (round(ratio[0], 4), round(ratio[1], 4)),
            **public_good_mobility,
            "congestion": (0.03, 0.20),
        },
        "redistribution_world": {
            "income_sigma": _widen((round(sigma - 0.03, 3), round(sigma + 0.03, 3)), DECADE_DRIFT["income_sigma"] * horizon_years / 10),
            "deadweight": (0.40, 0.90),
            **mobility,
            "congestion": (0.03, 0.20),
        },
    }


def _same_question_rho(root: Path, area: str) -> tuple[float, float] | None:
    """Range of between/within-province disagreement on one question across election studies."""
    f = root / "data" / "ces_vintages.json"
    if not f.exists():
        return None
    years = json.loads(f.read_text())["years"]
    vals = [v[area]["rho"] for v in years.values() if area in v and not v[area]["proxy"] and v[area]["rho"] > 0]
    return (min(vals), max(vals)) if vals else None


def _health_rho(root: Path) -> tuple[float, float]:
    """Range of between/within-province disagreement on health spending, same question, 2004-2011."""
    f = root / "data" / "ces_vintages.json"
    if f.exists():
        years = json.loads(f.read_text())["years"]
        vals = [v["health"]["rho"] for v in years.values()
                if "health" in v and not v["health"]["proxy"] and v["health"]["rho"] > 0]
        if vals:
            return min(vals), max(vals)
    return 0.186, 0.247


def range_set(name: str) -> dict:
    if name == "wide":
        return WIDE
    if name == "canada":
        return canada_ranges()
    raise ValueError(f"unknown range set {name!r}; use 'wide' or 'canada'")


WEAK_WINNER = 0.1  # a fixed rule keeping under 10% of the tailored gain is no clear winner
SIMPLICITY = {"local": 0, "central": 1, "floor": 2, "ceiling": 3, "matched": 4, "equalized": 5, "city": 6,
              "price": 7, "price_floor": 8, "foundation": 9, "equalized_both": 10,
              "legislature": 11}


def latin_hypercube(ranges: dict[str, tuple[float, float]], n: int, rng: random.Random) -> list[dict[str, float]]:
    columns = {}
    for name, (lo, hi) in ranges.items():
        strata = list(range(n))
        rng.shuffle(strata)
        columns[name] = [lo + (hi - lo) * (k + rng.random()) / n for k in strata]
    return [{name: columns[name][i] for name in ranges} for i in range(n)]


def world_ranges(domain_name: str, ranges: dict) -> dict:
    if domain_name == "redistribution":
        return dict(ranges["redistribution_world"])
    return {**ranges["public_good_world"], **ranges["domains"][domain_name]}


@lru_cache(maxsize=None)
def _cost_cases(view: str) -> tuple:
    """(cost to Canada, cost the province acts on), both relative to Ottawa's, sorted by the first.

    Canada-weighted averages, or (the _province views, a stress test) one province's cost for all."""
    cof = json.loads((Path(__file__).resolve().parent.parent / "validation" / "cost_of_funds.json").read_text())
    if view.endswith("_province"):
        return tuple(tuple(c) for c in cof["income_shifting"]["cases"][view.removesuffix("_province")])
    if view == "equal":  # control: both levels cost the same, Ottawa's cost as sampled
        return ((1.0, 1.0),)
    if view == "equal_joint":  # control: both cost the same, at Ottawa's computed cost
        return tuple(sorted((1.0, 1.0, c["federal_excess"]) for c in cof["income_shifting"]["canada_cases"]))
    if view == "social_only_avg":  # true cost, moved income to the average of the others, Ottawa's cost as sampled
        return tuple(sorted((c["social"], c["social"]) for c in cof["income_shifting"]["canada_cases"] if c["destination"] == "average"))
    if view.endswith("_avgdest"):  # moved income goes to the average of the other provinces, never all to Alberta
        keys = {"social_only_avgdest": ("social", "social"), "both_views_avgdest": ("social", "own")}[view]
        return tuple(sorted((c[keys[0]], c[keys[1]], c["federal_excess"]) for c in cof["income_shifting"]["canada_cases"]
                            if c["destination"] == "average"))
    if view.endswith("_joint"):  # third entry: Ottawa's own excess cost in the same case
        keys = {"social_only_joint": ("social", "social"), "both_views_joint": ("social", "own")}[view]
        return tuple(sorted((c[keys[0]], c[keys[1]], c["federal_excess"]) for c in cof["income_shifting"]["canada_cases"]))
    true, acted_on = {"social_only": ("social", "social"), "both_views": ("social", "own"), "all_lost": ("all_lost", "all_lost")}[view]
    return tuple(sorted((c[true], c[acted_on]) for c in cof["income_shifting"]["canada_cases"]))


MEASURED = {  # view: (destination, Ottawa's cost from the case, provinces act on their own cost)
    "measured": ("migration", True, True),
    "measured_true_only": ("migration", True, False),
    "measured_federal_range": ("migration", False, True),
    "measured_average": ("average", True, True),
    "measured_alberta": ("Alberta", True, True),
    # Personal tax over the CRA income distribution with elasticities by bracket
    # (income_shifting_distribution): all three schedules, or one.
    "dist": ("migration", True, True),
    "dist_pbo": ("migration", True, True),
    "dist_finance": ("migration", True, True),
    "dist_true_only": ("migration", True, False),
    "dist_federal_range": ("migration", False, True),
    "dist_no_equalization": ("migration", True, "plain"),  # provinces ignore what equalization returns
}
DIST_SCHEDULE = {"dist_pbo": "PBO", "dist_finance": "Finance"}


@lru_cache(maxsize=None)
def _mix_cases(destination: str, view: str = "measured") -> tuple:
    cof = json.loads((Path(__file__).resolve().parent.parent / "validation" / "cost_of_funds.json").read_text())
    shifting = cof["income_shifting"]
    if view.startswith("dist"):
        sched = DIST_SCHEDULE.get(view)
        return tuple(c for c in shifting["distribution_cases"]
                     if c["destination"] == destination and (sched is None or c["eti_schedule"] == sched))
    return tuple(c for c in shifting["mix_cases"] if c["destination"] == destination)


def _measured(base: World, view: str, u: float, params: dict) -> dict:
    """Costs from one computed case (validation/cost_of_funds.py, income_shifting_mix): each level its own
    tax mix, income moving between provinces. On the ten-province geography every province gets its own
    true and acted-on cost; otherwise the Canada-weighted averages."""
    dest, joint, own = MEASURED[view]
    cases = _mix_cases(dest, view)
    c = cases[min(int(u * len(cases)), len(cases) - 1)]
    params = {k: v for k, v in params.items() if k != "overhead_log_ratio"}
    fed = c["federal_excess"] if joint else params["national_overhead"]
    params["national_overhead"] = fed
    params["local_overhead"] = fed * c["social"]
    params["local_decision_overhead"] = fed * (c["own"] if own else c["social"])
    if base.geography == "provinces":
        by = list(c["by_province"].values())  # same order as geography.PROVINCES
        params["local_overhead_by_region"] = tuple(fed * v[0] for v in by)
        params["decision_overhead_by_region"] = tuple(fed * (v[2] if own == "plain" else v[1] if own else v[0]) for v in by)
    return params


def build(base: World, domain: Domain, params: dict[str, float]) -> tuple[World, Domain]:
    for view in MEASURED:
        if f"cost_case_{view}" in params:
            params = _measured(base, view, params[f"cost_case_{view}"], params)
    for view in [k.removeprefix("cost_case_") for k in params if k.startswith("cost_case_") and k[10:] not in MEASURED]:
        # A uniform draw picks one computed case, so the two costs stay consistent (validation/range_sensitivity.py).
        if f"cost_case_{view}" in params:
            cases = _cost_cases(view)
            social, acted_on, *federal = cases[min(int(params[f"cost_case_{view}"] * len(cases)), len(cases) - 1)]
            params = {k: v for k, v in params.items() if k != "overhead_log_ratio"}
            if federal:
                params["national_overhead"] = federal[0]
            params["overhead_ratio"] = social
            params["local_decision_overhead"] = params["national_overhead"] * acted_on
    if "overhead_log_ratio" in params and "overhead_ratio" not in params:
        # An explicit ratio (a threshold-map axis) takes precedence over the sampled log ratio.
        params = {**params, "overhead_ratio": math.exp(params["overhead_log_ratio"])}
    if "overhead_ratio" in params:
        params = {**params, "local_overhead": params["national_overhead"] * params["overhead_ratio"]}
    domain_fields = {k: v for k, v in params.items() if k in Domain.__dataclass_fields__}
    world_fields = {k: v for k, v in params.items() if k in World.__dataclass_fields__}
    d = replace(domain, **domain_fields)
    return replace(base, domains=(d,), **world_fields), d


def _task(args) -> tuple[float, float, float]:
    world, items, seed = args
    o = simulate(world, dict(items), seed)
    return o.welfare, o.migration, o.income_sorting


def _winner(cands: list[Policy], welfare: list[float]) -> int:
    """Index of the best candidate; exact ties go to the simplest mode (floor 0 is just local)."""
    top = max(welfare)
    tied = [i for i, w in enumerate(welfare) if w >= top - 1e-12]
    return min(tied, key=lambda i: (SIMPLICITY[cands[i].mode], i))


def analyse_domain(pool, base: World, domain: Domain, draws: int, seeds: int, rng: random.Random, log,
                   range_set_: dict | None = None) -> dict:
    ranges = world_ranges(domain.name, range_set_ or WIDE)
    samples = latin_hypercube(ranges, draws, rng)
    # Candidates depend on the domain's structure (a city level adds city rules), so
    # build them from a sampled domain, not the base one. Every sample shares the
    # same structure because the ranges are the same for all of them.
    cands = candidates(build(base, domain, samples[0])[1])
    tasks = []
    for j, params in enumerate(samples):
        world, d = build(base, domain, params)
        for c in cands:
            for k in range(seeds):
                tasks.append((world, ((d.name, c),), 10_000 * j + k))
    started = time.time()
    flat = list(pool.map(_task, tasks, chunksize=64))
    log(f"    {domain.name}: {len(tasks)} runs in {time.time() - started:.0f}s")

    # welfare[j][i] = mean over seeds for draw j, candidate i
    per = len(cands) * seeds
    welfare, realised = [], []
    local_index = cands.index(LOCAL)
    for j in range(draws):
        block = flat[j * per:(j + 1) * per]
        welfare.append([sum(b[0] for b in block[i * seeds:(i + 1) * seeds]) / seeds for i in range(len(cands))])
        loc = block[local_index * seeds:(local_index + 1) * seeds]
        realised.append({"migration": sum(b[1] for b in loc) / seeds, "income_spread": sum(b[2] for b in loc) / seeds})

    local_i = cands.index(LOCAL)
    winners = [_winner(cands, w) for w in welfare]
    best = [w[i] for w, i in zip(welfare, winners)]
    gain = [b - w[local_i] for b, w in zip(best, welfare)]
    mean_gain = sum(gain) / draws

    # Fixed policies: how much does committing to one, everywhere in the range, cost?
    fixed = []
    for i, c in enumerate(cands):
        regret = sorted(best[j] - welfare[j][i] for j in range(draws))
        fixed.append({
            "policy": c.label(), "mode": c.mode, "level": c.level,
            "mean_regret": sum(regret) / draws,
            "p95_regret": regret[int(0.95 * (draws - 1))],
            "gain_captured": 1 - (sum(regret) / draws) / mean_gain if mean_gain > 0 else 1.0,
        })
    robust = min(fixed, key=lambda f: (f["mean_regret"], SIMPLICITY[f["mode"]]))
    cautious = min(fixed, key=lambda f: (f["p95_regret"], SIMPLICITY[f["mode"]]))
    best_per_mode = {}
    for f in fixed:
        if f["mode"] not in best_per_mode or f["mean_regret"] < best_per_mode[f["mode"]]["mean_regret"]:
            best_per_mode[f["mode"]] = f

    modes = [cands[i].mode for i in winners]
    share = {m: modes.count(m) / draws for m in SIMPLICITY if modes.count(m)}

    drivers = []
    for name in ranges:
        values = sorted(s[name] for s in samples)
        cut = values[draws // 2]
        low = [modes[j] for j in range(draws) if samples[j][name] < cut]
        high = [modes[j] for j in range(draws) if samples[j][name] >= cut]
        dist = lambda xs: {m: xs.count(m) / len(xs) for m in SIMPLICITY} if xs else {}
        dl, dh = dist(low), dist(high)
        tv = 0.5 * sum(abs(dl.get(m, 0) - dh.get(m, 0)) for m in SIMPLICITY)
        drivers.append({
            "parameter": name, "range": ranges[name], "importance": tv,
            "low": {m: v for m, v in dl.items() if v}, "high": {m: v for m, v in dh.items() if v},
        })
    drivers.sort(key=lambda d: -d["importance"])

    points = [
        {**{k: round(v, 4) for k, v in samples[j].items()},
         "winner": cands[winners[j]].label(), "mode": modes[j], "gain": gain[j],
         "realised_migration": round(realised[j]["migration"], 5),
         "realised_income_spread": round(realised[j]["income_spread"], 4)}
        for j in range(draws)
    ]
    on_target = sum(0.12 <= r["income_spread"] <= 0.19 and r["migration"] <= 0.0075 for r in realised) / draws
    log(f"      wins: " + ", ".join(f"{m} {v:.0%}" for m, v in share.items())
        + f" | robust: {robust['policy']} (captures {robust['gain_captured']:.0%} of the tailored gain)")
    return {
        "domain": domain.name, "draws": draws, "seeds": seeds, "ranges": ranges,
        "win_share": share, "robust": robust, "cautious": cautious,
        "best_per_mode": best_per_mode, "mean_gain_over_local": mean_gain,
        "drivers": drivers, "points": points, "share_on_canadian_targets": on_target,
    }


def joint_world(base: World, params: dict[str, float]) -> World:
    """A world with every policy area, from one joint sample (keys "area.field" for areas)."""
    world_fields = {k: v for k, v in params.items() if "." not in k and k not in ("overhead_ratio", "overhead_log_ratio")}
    if "overhead_log_ratio" in params:
        world_fields["local_overhead"] = params["national_overhead"] * math.exp(params["overhead_log_ratio"])
    domains = []
    for d in base.domains:
        fields = {k.split(".", 1)[1]: v for k, v in params.items() if k.startswith(d.name + ".")}
        # An area's ranges can include world-level settings (schools' minority
        # moving-cost multiplier); those belong to the world, not the domain.
        for key in [k for k in fields if k not in Domain.__dataclass_fields__ and k in World.__dataclass_fields__]:
            world_fields[key] = fields.pop(key)
        domains.append(replace(d, **fields))
    return replace(base, domains=tuple(domains), **world_fields)


def separability_check(pool, base: World, n: int, seeds: int, rng: random.Random, log,
                       range_set_: dict | None = None) -> dict:
    """Does optimising domains one at a time miss interactions between them?"""
    rs_ = range_set_ or WIDE
    red = rs_["redistribution_world"]
    ranges = {**rs_["public_good_world"], "income_sigma": red["income_sigma"], "deadweight": red["deadweight"]}
    if "productivity_sd" in red:
        # The joint world contains redistribution, so it uses that world's calibration.
        ranges["productivity_sd"] = red["productivity_sd"]
    for name, rs in rs_["domains"].items():
        for k, v in rs.items():
            ranges[f"{name}.{k}"] = v
    rows = []
    for j, params in enumerate(latin_hypercube(ranges, n, rng)):
        world = joint_world(base, params)
        domains = list(world.domains)
        seed_list = [50_000 + 100 * j + k for k in range(seeds)]

        separate = {}
        for d in domains:
            single = replace(world, domains=(d,))
            scores = Evaluator(single, seed_list, pool).score([{d.name: c} for c in candidates(d)])
            welfare = [s.welfare for s in scores]
            separate[d.name] = candidates(d)[_winner(candidates(d), welfare)]

        ev = Evaluator(world, seed_list, pool)
        joint = coordinate_descent(ev, max_passes=3, log=lambda *_: None).best
        assembled = ev.score([separate])[0]
        local = ev.score([{d.name: LOCAL for d in domains}])[0]
        stakes = joint.welfare - local.welfare
        row = {
            "same_modes": sum(separate[k].mode == joint.arrangement[k].mode for k in separate),
            "domains": len(separate),
            "gain_kept": (assembled.welfare - local.welfare) / stakes if stakes > 0 else 1.0,
            "separate": {k: p.label() for k, p in separate.items()},
            "joint": {k: p.label() for k, p in joint.arrangement.items()},
        }
        rows.append(row)
        log(f"    world {j + 1}/{n}: modes agree {row['same_modes']}/{row['domains']}, "
            f"one-at-a-time keeps {row['gain_kept']:.0%} of the joint gain")
    return {
        "worlds": n,
        "mode_agreement": sum(r["same_modes"] for r in rows) / sum(r["domains"] for r in rows),
        "min_gain_kept": min(r["gain_kept"] for r in rows),
        "mean_gain_kept": sum(r["gain_kept"] for r in rows) / n,
        "rows": rows,
    }


def run_uncertainty(out_dir: Path, draws: int = 200, seeds: int = 3, check_worlds: int = 8,
                    workers: int | None = None, log=print, ranges: str = "wide",
                    only: list[str] | None = None) -> dict:
    """Run the analysis. With `only`, re-run just those policy areas (and the
    cross-check) and keep the others from the saved results; safe because each
    area draws from its own random stream."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rs = range_set(ranges)
    # One random stream per policy area (and one for the cross-check), so changing
    # one area's ranges can't shift another area's samples.
    stream = lambda name: random.Random(f"20261008:{name}")
    started = time.time()
    suffix = "" if ranges == "wide" else f"_{ranges}"
    saved = out_dir / f"uncertainty{suffix}.json"
    out = {"draws": draws, "seeds": seeds, "ranges": ranges, "domains": {}}
    if only:
        previous = json.loads(saved.read_text())
        if (previous["draws"], previous["seeds"]) != (draws, seeds):
            raise ValueError("--only needs the same --draws and --seeds as the saved run")
        out["domains"] = previous["domains"]
    with make_pool(workers) as pool:
        log(f"A. sampling worlds per policy area ({ranges} ranges)")
        for d in DEFAULT_WORLD.domains:
            if only and d.name not in only:
                continue
            out["domains"][d.name] = analyse_domain(pool, DEFAULT_WORLD, d, draws, seeds, stream(d.name), log, rs)
        log("B. checking one-domain-at-a-time against joint optimisation")
        out["separability"] = separability_check(pool, DEFAULT_WORLD, check_worlds, seeds, stream("separability"), log, rs)
    out["seconds"] = round(time.time() - started, 1)
    out["domains"] = {d.name: out["domains"][d.name] for d in DEFAULT_WORLD.domains}  # keep a stable order
    saved.write_text(json.dumps(out, indent=2))
    (out_dir / f"robust_arrangement{suffix}.jur").write_text(robust_jur(out))
    return out


def robust_jur(out: dict) -> str:
    from .bridge import law_line

    lines = [
        "# The policy per domain with the lowest expected regret across all sampled worlds.",
        f"# {out['draws']} sampled worlds per domain, {out['seeds']} seeds each.",
        "",
        "scope nation {",
    ]
    for name, r in out["domains"].items():
        f = r["robust"]
        if f["gain_captured"] < WEAK_WINNER:
            # No fixed national rule earns its keep here; say so rather than
            # dressing up a near-tie as a recommendation.
            lines.append(f"{'  law ' + name + ': shadow':<40}# no rule clearly wins; best ({f['policy']}) keeps {f['gain_captured']:.0%}")
            continue
        decl = "  " + law_line(name, Policy(f["mode"], f["level"]))
        lines.append(f"{decl:<40}# wins {r['win_share'].get(f['mode'], 0):.0%} of worlds; keeps {f['gain_captured']:.0%} of the tailored gain")
    lines.append("}")
    return "\n".join(lines) + "\n"
