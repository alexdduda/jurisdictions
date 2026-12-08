import unittest
from dataclasses import replace

from tiebout.bridge import jur_to_arrangement
from tiebout.config import DEFAULT_WORLD
from tiebout.model import Domain, Policy, World, simulate, torus_neighbors

SMALL = dict(grid=3, agents_per_region=30, steps=6, measure_steps=2)


def world(*domains, **changes):
    return World(domains=tuple(domains), **{**SMALL, **changes})


class Mechanics(unittest.TestCase):
    def test_deterministic_for_a_seed(self):
        w = replace(DEFAULT_WORLD, **SMALL)
        self.assertEqual(simulate(w, {}, 3).welfare, simulate(w, {}, 3).welfare)

    def test_torus_has_four_neighbours(self):
        self.assertTrue(all(len(n) == 4 for n in torus_neighbors(4)))

    def test_unknown_domain_rejected(self):
        with self.assertRaises(KeyError):
            simulate(world(Domain("a")), {"b": Policy("central", 0.5)})

    def test_population_is_conserved(self):
        w = world(Domain("a", heterogeneity=0.3), move_share=0.5)
        o = simulate(w, {}, 1)
        self.assertGreaterEqual(o.crowding, 1.0)


class Economics(unittest.TestCase):
    """The model should reproduce the textbook results it is built on."""

    def test_spillovers_cause_local_underprovision(self):
        s = 0.6
        w = world(Domain("env", heterogeneity=0.0, within=0.0, spillover=s), move_share=0.0)
        o = simulate(w, {}, 0)
        self.assertAlmostEqual(o.policy_mean["env"], 0.5 * (1 - s), places=6)

    def test_matching_at_the_spillover_rate_restores_the_optimum(self):
        s = 0.6
        w = world(Domain("env", heterogeneity=0.0, within=0.0, spillover=s), move_share=0.0, national_overhead=0.0)
        o = simulate(w, {"env": Policy("matched", s)}, 0)
        self.assertAlmostEqual(o.policy_mean["env"], 0.5, places=6)
        self.assertGreater(o.welfare, simulate(w, {}, 0).welfare)

    def test_uniform_policy_costs_fit_when_regions_differ(self):
        w = world(Domain("schools", heterogeneity=0.3, within=0.0), move_share=0.0)
        self.assertGreater(simulate(w, {}, 0).welfare, simulate(w, {"schools": Policy("central", 0.5)}, 0).welfare)

    def test_scale_economies_favour_the_centre_when_tastes_agree(self):
        w = world(Domain("transit", heterogeneity=0.0, within=0.05, scale=0.4), move_share=0.0)
        self.assertGreater(simulate(w, {"transit": Policy("central", 0.8)}, 0).welfare, simulate(w, {}, 0).welfare)

    def test_mobility_sorts_people_by_income_under_local_redistribution(self):
        red = Domain("redistribution", kind="redistribution")
        still = simulate(world(red, move_share=0.0, steps=12), {}, 0)
        mobile = simulate(world(red, move_share=0.5, steps=12), {}, 0)
        self.assertGreater(mobile.income_sorting, still.income_sorting)

    def test_floor_is_binding(self):
        w = world(Domain("env", spillover=0.6), move_share=0.0)
        o = simulate(w, {"env": Policy("floor", 0.45)}, 0)
        self.assertGreaterEqual(o.policy_mean["env"], 0.45 - 1e-9)


class Bridge(unittest.TestCase):
    def test_reads_laws_from_scopelang(self):
        src = """
            scope nation {
              law schools: shadow
              law environment: floor = 0.5
              law transit: preempt = 0.6
              law redistribution: matched = 0.2
            }"""
        arr, warnings = jur_to_arrangement(src, DEFAULT_WORLD)
        self.assertEqual(warnings, [])
        self.assertEqual(arr["schools"], Policy())
        self.assertEqual(arr["environment"], Policy("floor", 0.5))
        self.assertEqual(arr["transit"], Policy("central", 0.6))
        self.assertEqual(arr["redistribution"], Policy("matched", 0.2))

    def test_unknown_law_is_a_warning(self):
        _, warnings = jur_to_arrangement("scope nation { law defence: preempt = 1 }", DEFAULT_WORLD)
        self.assertTrue(any("defence" in w for w in warnings))

    def test_preempt_needs_a_level(self):
        with self.assertRaises(ValueError):
            jur_to_arrangement("scope nation { law transit: preempt }", DEFAULT_WORLD)


class RegionalProductivity(unittest.TestCase):
    """Validation tests 2 and 3 found Canadians move for income and richer provinces spend more."""

    def _run(self, world, arrangement=None, seed=0):
        from tiebout.model import _Run
        run = _Run(world, arrangement or {}, seed)
        run.run()
        return run

    def test_off_by_default(self):
        w = world(Domain("a"))
        self.assertEqual(w.productivity_sd, 0.0)
        self.assertEqual(Domain("a").capacity_elasticity, 0.0)

    def test_richer_regions_provide_more_when_capacity_matters(self):
        w = world(Domain("a", heterogeneity=0.0, within=0.0, capacity_elasticity=1.0),
                  productivity_sd=0.3, move_share=0.0)
        from tiebout.model import _Run
        run = _Run(w, {}, 0)
        residents = [[i for i, r in enumerate(run.region) if r == k] for k in range(run.R)]
        p = run.region_state(residents)[0][-1]
        rich = max(range(run.R), key=lambda r: run.regional_income[r])
        poor = min(range(run.R), key=lambda r: run.regional_income[r])
        self.assertGreater(p[rich], p[poor])

    def test_without_capacity_income_does_not_change_provision(self):
        w = world(Domain("a", heterogeneity=0.0, within=0.0), productivity_sd=0.3, move_share=0.0)
        from tiebout.model import _Run
        run = _Run(w, {}, 0)
        residents = [[i for i, r in enumerate(run.region) if r == k] for k in range(run.R)]
        p = run.region_state(residents)[0][-1]
        self.assertAlmostEqual(max(p), min(p))

    def test_people_move_toward_productive_regions(self):
        w = world(Domain("a", heterogeneity=0.0), productivity_sd=0.3, move_share=0.5, moving_cost=0.0, steps=12)
        run = self._run(w)
        pops = [run.region.count(r) for r in range(run.R)]
        best = max(range(run.R), key=lambda r: run.productivity[r])
        worst = min(range(run.R), key=lambda r: run.productivity[r])
        self.assertGreater(pops[best], pops[worst])



class EqualizationAndInequality(unittest.TestCase):
    """Added after the second audit: Canada's actual rule, and a sensitivity check."""

    def test_equalization_does_nothing_without_capacity_effects(self):
        w = world(Domain("a", heterogeneity=0.2), productivity_sd=0.2, move_share=0.0)
        a = simulate(w, {}, 0).welfare
        b = simulate(w, {"a": Policy("equalized", 1.0)}, 0).welfare
        self.assertAlmostEqual(a, b, places=12)

    def test_equalization_raises_provision_in_poor_regions(self):
        w = world(Domain("a", heterogeneity=0.0, within=0.0, capacity_elasticity=1.0),
                  productivity_sd=0.3, move_share=0.0)
        from tiebout.model import _Run
        runs = {}
        for mode in ("local", "equalized"):
            run = _Run(w, {"a": Policy(mode, 1.0)}, 0)
            residents = [[i for i, r in enumerate(run.region) if r == k] for k in range(run.R)]
            runs[mode] = (run, run.region_state(residents)[0][-1])
        run, local = runs["local"]
        _, equalized = runs["equalized"]
        poor = min(range(run.R), key=lambda r: run.regional_income[r])
        rich = max(range(run.R), key=lambda r: run.regional_income[r])
        self.assertGreater(equalized[poor], local[poor])
        self.assertAlmostEqual(equalized[rich], local[rich])

    def test_log_utility_is_the_default(self):
        red = Domain("redistribution", kind="redistribution")
        w = world(red, move_share=0.0)
        self.assertEqual(w.inequality_aversion, 1.0)
        self.assertAlmostEqual(simulate(w, {}, 0).welfare, simulate(replace(w, inequality_aversion=1.0), {}, 0).welfare)

    def test_more_inequality_aversion_favours_more_redistribution(self):
        red = Domain("redistribution", kind="redistribution")
        gains = []
        for a in (0.5, 2.0):
            w = world(red, move_share=0.0, inequality_aversion=a)
            gains.append(simulate(w, {"redistribution": Policy("central", 0.4)}, 0).welfare
                         - simulate(w, {"redistribution": Policy("central", 0.1)}, 0).welfare)
        self.assertGreater(gains[1], gains[0])



class CityLevel(unittest.TestCase):
    """Two tiers inside each region: city and countryside."""

    def test_off_unless_configured(self):
        self.assertFalse(Domain("t").two_tier)
        self.assertTrue(Domain("t", metro_spillover=0.2).two_tier)

    def test_province_rule_matches_one_tier_when_city_effects_vanish(self):
        one = world(Domain("t", heterogeneity=0.1), move_share=0.0)
        two = world(Domain("t", heterogeneity=0.1, metro_spillover=1e-9), move_share=0.0)
        self.assertAlmostEqual(simulate(one, {}, 0).welfare, simulate(two, {}, 0).welfare, places=6)

    def test_cities_win_when_density_differs_and_commuting_does_not_spill(self):
        w = world(Domain("t", heterogeneity=0.0, within=0.05, urban_premium=0.6, metro_spillover=1e-9), move_share=0.0)
        self.assertGreater(simulate(w, {"t": Policy("city")}, 0).welfare, simulate(w, {}, 0).welfare)

    def test_provinces_win_when_commuting_spills_and_density_is_equal(self):
        w = world(Domain("t", heterogeneity=0.0, within=0.05, metro_spillover=0.6), move_share=0.0)
        self.assertGreater(simulate(w, {}, 0).welfare, simulate(w, {"t": Policy("city")}, 0).welfare)

    def test_federal_grant_to_cities_corrects_their_spillover_blind_spot(self):
        w = world(Domain("t", heterogeneity=0.0, within=0.05, urban_premium=0.4, metro_spillover=0.4),
                  move_share=0.0, national_overhead=0.0)
        self.assertGreater(simulate(w, {"t": Policy("city", 0.4)}, 0).welfare, simulate(w, {"t": Policy("city")}, 0).welfare)


    def test_uncertainty_offers_city_rules_for_transit(self):
        # Regression: candidates were once built from the base domain, which has no
        # city level, so "cities decide" was never tried in the uncertainty analysis.
        import random
        from tiebout.uncertainty import build, canada_ranges, latin_hypercube, world_ranges
        from tiebout.optimize import candidates
        from tiebout.config import TRANSIT
        sample = latin_hypercube(world_ranges("transit", canada_ranges()), 1, random.Random(0))[0]
        self.assertTrue(any(p.mode == "city" for p in candidates(build(DEFAULT_WORLD, TRANSIT, sample)[1])))



class ManyCities(unittest.TestCase):
    """Every census metropolitan area as its own place (tiebout/cities.py)."""

    def test_one_city_profile_reproduces_the_two_place_model_exactly(self):
        from tiebout import cities
        d = Domain("t", heterogeneity=0.1, within=0.25, spillover=0.05, scale=0.3,
                   urban_premium=0.3, metro_spillover=0.1, capacity_elasticity=0.2)
        base = world(d, productivity_sd=0.1)
        cities.CITY_PROFILES["_two"] = lambda: (((base.urban_share, 0.5), (1 - base.urban_share, -0.5)),) * 16
        try:
            for pol in (Policy("local"), Policy("central", 0.6), Policy("city", 0.2), Policy("equalized", 0.5),
                        Policy("floor", 0.4), Policy("matched", 0.3)):
                self.assertEqual(simulate(base, {"t": pol}, 1).welfare,
                                 simulate(replace(base, city_profile="_two"), {"t": pol}, 1).welfare, pol.label())
        finally:
            del cities.CITY_PROFILES["_two"]

    def test_canada_profile_covers_every_metro_area_and_matches_census_totals(self):
        from tiebout import cities
        s = cities.summary()
        self.assertEqual(s["cmas"], 36)  # 35 CMAs, Ottawa-Gatineau split by province
        self.assertAlmostEqual(s["cma_share_of_population"], 0.71, places=2)
        self.assertTrue(2.5 < s["rural_transit"] < 3.5)
        profile = cities.canada_profile()
        self.assertEqual(len(profile), 16)
        for places in profile:
            self.assertAlmostEqual(sum(share for share, _ in places), 1.0, places=9)
            self.assertEqual(places[-1][1], -0.5)  # countryside last
        named = {name for g in s["groups"].values() for p in g for name in p["place"].split(" + ")}
        self.assertEqual(len(named - {"outside metropolitan areas"}), 36)

    def test_average_metro_resident_keeps_the_calibrated_urban_premium(self):
        # Offsets are scaled so the population-weighted metro resident sits at +1/2.
        from tiebout import cities
        rows = cities._rows()
        off = dict(zip((p["name"] for g in cities.GROUPS for p in cities.group_places(g, rows)),
                       (o for g in cities.GROUPS for _, o in cities.offsets(cities.group_places(g, rows), rows))))
        m = cities.rural_transit(rows)
        mc = sum(r["pop"] * r["transit"] for r in rows) / sum(r["pop"] for r in rows)
        self.assertAlmostEqual(off["Toronto"], (24.3 - m) / (mc - m) - 0.5, places=9)
        self.assertAlmostEqual(sum(r["pop"] * ((r["transit"] - m) / (mc - m) - 0.5) for r in rows)
                               / sum(r["pop"] for r in rows), 0.5, places=9)

    def test_profile_is_inert_without_a_city_level(self):
        d = Domain("t", heterogeneity=0.1)
        self.assertEqual(simulate(world(d), {}, 0).welfare, simulate(world(d, city_profile="canada"), {}, 0).welfare)


class CarbonPricing(unittest.TestCase):
    """Regulatory goods: private abatement costs that differ by region, priced or mandated."""

    def climate(self, **kw):
        return Domain("c", heterogeneity=0.0, within=0.05, spillover=0.8, private_costs=True, **kw)

    def best(self, w, mode, levels):
        return max(simulate(w, {"c": Policy(mode, lv)}, 0).welfare for lv in levels)

    def test_price_beats_uniform_standard_when_costs_differ(self):
        w = world(self.climate(abatement_sd=0.8), move_share=0.0)
        price = self.best(w, "price", [0.2 * k for k in range(1, 9)])
        standard = self.best(w, "central", [0.1 * k for k in range(1, 9)])
        self.assertGreater(price, standard)

    def test_price_and_standard_tie_when_costs_are_equal(self):
        w = world(self.climate(abatement_sd=0.0), move_share=0.0)
        price = simulate(w, {"c": Policy("price", 0.8)}, 0).welfare
        standard = simulate(w, {"c": Policy("central", 0.4)}, 0).welfare
        self.assertAlmostEqual(price, standard, places=9)

    def test_high_cost_regions_want_less(self):
        from tiebout.model import _Run
        from statistics import mean
        w = world(self.climate(abatement_sd=0.8, abatement_taste_corr=0.9), move_share=0.0, grid=4)
        w = replace(w, domains=(replace(w.domains[0], heterogeneity=0.2),))
        run = _Run(w, {}, 0)
        a = run.abatement["c"]
        taste = [mean(run.tastes["c"][i] for i in range(run.N) if run.region[i] == r) for r in range(run.R)]
        hi, lo = max(range(run.R), key=lambda r: a[r]), min(range(run.R), key=lambda r: a[r])
        self.assertLess(taste[hi], taste[lo])

    def test_no_cost_of_public_funds_for_private_costs(self):
        w0 = world(self.climate(abatement_sd=0.5), move_share=0.0)
        w1 = replace(w0, national_overhead=2.0, local_overhead=2.0)
        for mode, lv in (("price", 0.8), ("central", 0.4), ("local", 0.0)):
            self.assertAlmostEqual(simulate(w0, {"c": Policy(mode, lv)}, 0).welfare,
                                   simulate(w1, {"c": Policy(mode, lv)}, 0).welfare, places=12)



class LanguageAndSchools(unittest.TestCase):
    """Official-language minorities: curriculum content and mobility."""

    def test_canada_profile_matches_census_shape(self):
        from tiebout.model import LANGUAGE_PROFILES
        p = LANGUAGE_PROFILES["canada"]
        self.assertEqual(len(p), 16)
        self.assertEqual(sum(1 for x in p if x > 0.8), 3)          # Quebec-like regions
        self.assertAlmostEqual(sum(p) / len(p), 0.195, places=2)    # vs 21.4% in 2021

    def test_national_standard_costs_minorities_unless_accommodated(self):
        sch = Domain("s", heterogeneity=0.05, content_weight=0.3)
        w = world(sch, move_share=0.0, grid=4, language_profile="canada")
        base = simulate(w, {"s": Policy("central", 0.4)}, 0).welfare
        accommodated = simulate(replace(w, domains=(replace(sch, national_accommodation=1.0),)),
                                {"s": Policy("central", 0.4)}, 0).welfare
        self.assertGreater(accommodated, base)

    def test_provincial_rules_carry_no_content_cost(self):
        sch = Domain("s", heterogeneity=0.05)
        w0 = world(sch, move_share=0.0, grid=4, language_profile="canada")
        w1 = replace(w0, domains=(replace(sch, content_weight=0.3),))
        for mode, lv in (("local", 0.0), ("floor", 0.3), ("equalized", 1.0)):
            self.assertAlmostEqual(simulate(w0, {"s": Policy(mode, lv)}, 0).welfare,
                                   simulate(w1, {"s": Policy(mode, lv)}, 0).welfare, places=12)

    def test_cross_check_routes_world_settings_from_area_ranges(self):
        # Regression: schools' minority_move_mult is a World field; the cross-check
        # once passed it to the Domain and crashed.
        from tiebout.uncertainty import joint_world
        w = joint_world(DEFAULT_WORLD, {"national_overhead": 1.0, "schools.content_weight": 0.2,
                                        "schools.minority_move_mult": 3.0})
        self.assertEqual(w.minority_move_mult, 3.0)
        self.assertEqual(w.domain("schools").content_weight, 0.2)

    def test_minorities_move_less_with_a_higher_moving_cost(self):
        from tiebout.model import _Run
        sch = Domain("s", heterogeneity=0.2)
        w = world(sch, move_share=0.5, moving_cost=0.01, grid=4, language_profile="canada", steps=8)
        moves = {}
        for mult in (1.0, 50.0):
            run = _Run(replace(w, minority_move_mult=mult), {}, 0)
            start = list(run.region)
            run.run()
            moves[mult] = sum(1 for i in range(run.N) if run.minority[i] and run.region[i] != start[i])
        self.assertLess(moves[50.0], moves[1.0])


    def test_welfare_by_origin_averages_to_total(self):
        # validation/feasibility.py reads per-region welfare; with equal starting
        # regions its mean must be the reported total.
        sch = Domain("s", heterogeneity=0.2)
        o = simulate(world(sch, move_share=0.3, grid=4, steps=6), {"s": Policy("central", 0.5)}, 1)
        self.assertEqual(len(o.by_origin), 16)
        self.assertAlmostEqual(sum(o.by_origin) / 16, o.welfare, places=9)

    def test_ranges_rebuilt_from_older_data_keep_todays_by_default(self):
        from tiebout.uncertainty import canada_ranges
        self.assertEqual(canada_ranges(), canada_ranges(emissions_spread=0.66))
        pair = canada_ranges(capacity={k: {"income_elasticity": (0.2, 0.6)} for k in ("schools", "environment", "transit")})
        self.assertEqual(pair["domains"]["schools"]["capacity_elasticity"], (0.075, 0.375))


    def test_province_profile_uses_measured_values(self):
        from tiebout.model import _Run
        from tiebout.provinces import profile
        prof = profile("canada")
        self.assertEqual(len(prof["names"]), 16)
        self.assertAlmostEqual(sum(prof["abatement"]) / 16, 1.0, places=9)
        self.assertGreater(prof["abatement"][prof["names"].index("Alberta")], 2.5)
        w = replace(DEFAULT_WORLD, province_profile="canada")
        run = _Run(w, {}, 3)
        self.assertEqual(run.abatement["climate"], list(prof["abatement"]))
        self.assertEqual(run.productivity, list(prof["income"]))
        # Quebec's regions want the carbon tax more than Alberta's.
        n = w.agents_per_region
        q, a = prof["names"].index("Quebec"), prof["names"].index("Alberta")
        mean_taste = lambda r: sum(run.tastes["climate"][r * n:(r + 1) * n]) / n
        self.assertGreater(mean_taste(q), mean_taste(a))


class TestDecisionCost(unittest.TestCase):
    """A region can act on a cost of money that differs from what it costs the country."""

    def world(self, **kw):
        from dataclasses import replace
        from tiebout.config import DEFAULT_WORLD
        return replace(DEFAULT_WORLD, domains=(DEFAULT_WORLD.domain("schools"),), local_overhead=0.4, **kw)

    def outcome(self, **kw):
        from tiebout.model import simulate
        return simulate(self.world(**kw), {}, 1)

    def test_default_is_the_true_cost(self):
        self.assertEqual(self.outcome().welfare, self.outcome(local_decision_overhead=0.4).welfare)

    def test_misjudging_the_cost_either_way_lowers_welfare(self):
        right = self.outcome().welfare
        self.assertLess(self.outcome(local_decision_overhead=3.0).welfare, right)
        self.assertLess(self.outcome(local_decision_overhead=0.0).welfare, right)

    def test_cost_cases_set_both_costs(self):
        from tiebout.config import DEFAULT_WORLD
        from tiebout.uncertainty import _cost_cases, build
        cases = _cost_cases("both_views")
        w, _ = build(DEFAULT_WORLD, DEFAULT_WORLD.domain("schools"), {"national_overhead": 0.5, "cost_case_both_views": 0.0})
        self.assertAlmostEqual(w.local_overhead, 0.5 * cases[0][0])
        self.assertAlmostEqual(w.decision_overhead, 0.5 * cases[0][1])

    def test_regional_costs_equal_to_the_uniform_one_change_nothing(self):
        from dataclasses import replace
        from tiebout.config import DEFAULT_WORLD
        from tiebout.model import simulate
        w = replace(DEFAULT_WORLD, domains=(DEFAULT_WORLD.domain("schools"),), geography="provinces",
                    local_overhead=0.3, local_decision_overhead=0.2)
        same = replace(w, local_overhead_by_region=(0.3,) * 10, decision_overhead_by_region=(0.2,) * 10)
        self.assertEqual(simulate(w, {}, 1).welfare, simulate(same, {}, 1).welfare)

    def test_a_dearer_province_provides_less(self):
        from dataclasses import replace
        from tiebout.config import DEFAULT_WORLD
        from tiebout.model import simulate
        w = replace(DEFAULT_WORLD, domains=(DEFAULT_WORLD.domain("schools"),), geography="provinces", local_overhead=0.3)
        dear = replace(w, decision_overhead_by_region=(0.3,) * 8 + (3.0, 0.3))  # Alberta, ninth
        self.assertLess(simulate(dear, {}, 1).policy_mean["schools"], simulate(w, {}, 1).policy_mean["schools"])

    def test_measured_costs_follow_the_province_order(self):
        import json
        from pathlib import Path
        from tiebout.geography import PROVINCES
        import tiebout.canada as ca
        self.assertEqual(len(PROVINCES), len(ca.PROVINCES))
        case = json.loads((Path(__file__).resolve().parent.parent / "validation" / "cost_of_funds.json").read_text())["income_shifting"]["mix_cases"][0]
        self.assertEqual(list(case["by_province"]), ca.PROVINCES)
        self.assertEqual(ca.PROVINCES[8], "Alberta")
        self.assertEqual(PROVINCES[8], "AB")


class DistributionCost(unittest.TestCase):
    """Cost of funds over the CRA income distribution (validation/cost_of_funds.py)."""

    def setUp(self):
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "validation"))
        import cost_of_funds
        self.c = cost_of_funds

    def test_eti_follows_federal_brackets(self):
        s = self.c.ETI_SCHEDULES["PBO"]
        self.assertEqual(self.c.eti(s, 100_000), 0.1)
        self.assertEqual(self.c.eti(s, 200_000), 0.2)
        self.assertEqual(self.c.eti(s, 500_000), 0.38)

    def test_percentile_schedule_splits_classes(self):
        s = self.c.ETI_SCHEDULES["Finance"]
        self.assertEqual(self.c.eti(s, 50_000, (45_000, 50_000)), 0.1)
        self.assertEqual(self.c.eti(s, 180_000, (150_000, 250_000)), 0.3)
        mixed = self.c.eti(s, 120_000, (100_000, 150_000))  # straddles the top-10% and top-5% thresholds
        self.assertTrue(0.1 < mixed < 0.3)
        self.assertAlmostEqual(self.c.eti(s, 500_000, (250_000, float("inf")), 1.0), 0.67)
        self.assertEqual(self.c.band("250000 and over"), (250_000.0, float("inf")))
        self.assertEqual(self.c.band("100000 - 149999"), (100_000.0, 150_000.0))

    def test_one_class_reproduces_the_flat_formula(self):
        # One province, one class, tax equal to the marginal rate times income: the excess
        # cost is the textbook e*t/(1-t)/(1 - e*t/(1-t)), i.e. mcf(e, t) - 1.
        e, fr = 0.25, 0.3
        y = 1.0
        mech, lost = fr * y, e * y * fr / (1 - fr) * fr
        self.assertAlmostEqual(lost / (mech - lost), self.c.mcf(e, fr) - 1, places=12)

    def test_equalization_returns_nothing_to_non_receivers(self):
        eq = self.c.equalization_offset(self.c.income_classes())
        for p in ("Saskatchewan", "Alberta", "British Columbia"):
            self.assertEqual(eq["keep"][p], 0.0)
        for p in self.c.EQUALIZATION:
            self.assertTrue(0 < eq["keep"][p] < 1)
        self.assertTrue(0.05 < eq["personal_rate"] < 0.12)
        self.assertTrue(0.8 < eq["lag"] < 1)
        without = self.c.equalization_offset(self.c.income_classes(), ontario_receives=False)
        self.assertEqual(without["keep"]["Ontario"], 0.0)
        self.assertLess(without["keep"]["Quebec"], eq["keep"]["Quebec"])  # Quebec is then a larger share of receivers

    def test_cases_cover_every_province_and_schedule(self):
        import json
        from pathlib import Path
        cases = json.loads((Path(__file__).resolve().parent.parent / "validation" / "cost_of_funds.json").read_text())["income_shifting"].get("distribution_cases")
        if cases is None:
            self.skipTest("cost_of_funds.json not rebuilt yet")
        import tiebout.canada as ca
        self.assertEqual({c["eti_schedule"] for c in cases}, set(self.c.ETI_SCHEDULES))
        for c in cases:
            self.assertEqual(list(c["by_province"]), ca.PROVINCES)
            self.assertGreater(c["federal_excess"], 0)


if __name__ == "__main__":
    unittest.main()


class GrantDesigns(unittest.TestCase):
    """Foundation grants and two-way equalization (added with the grant-design fix)."""

    def _levels(self, w, policy):
        from tiebout.model import _Run
        run = _Run(w, {"a": policy}, 0)
        residents = [[i for i, r in enumerate(run.region) if r == k] for k in range(run.R)]
        return run, run.region_state(residents)[0][-1]

    def test_foundation_zero_is_local(self):
        w = world(Domain("a", heterogeneity=0.2), move_share=0.0)
        self.assertAlmostEqual(simulate(w, {}, 0).welfare, simulate(w, {"a": Policy("foundation", 0.0)}, 0).welfare, places=12)

    def test_foundation_is_a_floor_the_nation_pays_for(self):
        w = world(Domain("a", heterogeneity=0.2, within=0.0), move_share=0.0, national_overhead=0.0, local_overhead=0.0)
        _, floor = self._levels(w, Policy("floor", 0.6))
        _, found = self._levels(w, Policy("foundation", 0.6))
        self.assertEqual(floor, found)  # same levels
        # With free national money and no capacity effects, paying for the floor
        # nationally only moves costs around: welfare equal to the unfunded floor.
        self.assertAlmostEqual(simulate(w, {"a": Policy("floor", 0.6)}, 0).welfare,
                               simulate(w, {"a": Policy("foundation", 0.6)}, 0).welfare, places=9)

    def test_foundation_helps_poor_regions_when_local_money_is_dear_there(self):
        w = world(Domain("a", heterogeneity=0.0, within=0.0, capacity_elasticity=1.0),
                  productivity_sd=0.3, move_share=0.0, national_overhead=0.0)
        self.assertGreater(simulate(w, {"a": Policy("foundation", 0.4)}, 0).welfare,
                           simulate(w, {"a": Policy("floor", 0.4)}, 0).welfare)

    def test_two_way_equalization_lowers_rich_regions(self):
        w = world(Domain("a", heterogeneity=0.0, within=0.0, capacity_elasticity=1.0),
                  productivity_sd=0.3, move_share=0.0)
        run, local = self._levels(w, Policy("local"))
        _, one = self._levels(w, Policy("equalized", 1.0))
        _, both = self._levels(w, Policy("equalized_both", 1.0))
        rich = max(range(run.R), key=lambda r: run.regional_income[r])
        poor = min(range(run.R), key=lambda r: run.regional_income[r])
        self.assertLess(both[rich], local[rich])
        self.assertAlmostEqual(one[rich], local[rich])
        self.assertAlmostEqual(both[poor], one[poor])

    def test_bridge_round_trips_new_modes(self):
        src = """
            scope nation {
              law schools: funded = 0.4
              law health: levelled = 0.5
            }"""
        arr, warnings = jur_to_arrangement(src, DEFAULT_WORLD)
        self.assertEqual(warnings, [])
        self.assertEqual(arr["schools"], Policy("foundation", 0.4))
        self.assertEqual(arr["health"], Policy("equalized_both", 0.5))


class Housing(unittest.TestCase):
    def test_off_by_default(self):
        self.assertEqual(DEFAULT_WORLD.housing, 0.0)

    def test_rent_paid_equals_rent_received(self):
        from tiebout.model import _Run
        w = world(Domain("a", heterogeneity=0.2), productivity_sd=0.2, housing=0.25, move_share=0.3)
        run = _Run(w, {}, 0)
        residents = [[i for i, r in enumerate(run.region) if r == k] for k in range(run.R)]
        pops = [len(x) for x in residents]
        run.housing_step(residents, pops)
        total = sum(run.net_rent(i, run.region[i], pops) for i in range(run.N))
        self.assertAlmostEqual(total, 0.0, places=6)

    def test_housing_prices_poorer_people_out_of_richer_regions(self):
        # Rent is the same amount for every resident of a region, so it weighs more
        # on low incomes: housing raises sorting by income rather than damping it.
        red = Domain("redistribution", kind="redistribution")
        base = dict(move_share=0.3, steps=12, moving_cost=0.02, productivity_sd=0.05, income_sigma=0.9)
        sorting = [sum(simulate(world(red, housing=h, **base), {}, s).income_sorting for s in range(3))
                   for h in (0.0, 0.3)]
        self.assertGreater(sorting[1], sorting[0])


class RealGeography(unittest.TestCase):
    def test_borders_are_symmetric(self):
        from tiebout.geography import layout
        from tiebout.geography import GEOGRAPHIES
        for g in GEOGRAPHIES:
            _, _, nbrs, _ = layout(g, 1600)
            for r, ns in enumerate(nbrs):
                self.assertTrue(ns, g)
                for n in ns:
                    self.assertIn(r, nbrs[n], (g, r, n))

    def test_sizes_follow_population(self):
        from tiebout.geography import MIN_AGENTS, layout
        codes, counts, _, shares = layout("provinces", 1600)
        self.assertEqual(len(codes), 10)
        self.assertEqual(counts[codes.index("ON")], max(counts))
        self.assertTrue(all(c >= MIN_AGENTS for c in counts))

    def test_provinces_world_runs_with_profiles(self):
        w = replace(DEFAULT_WORLD, geography="provinces", province_profile="canada", steps=4, measure_steps=1)
        o = simulate(w, {"climate": Policy("price", 1.2), "transit": Policy("central", 0.4)}, 0)
        self.assertEqual(len(o.by_origin), 10)

    def test_weights_make_welfare_population_weighted(self):
        from tiebout.model import _Run
        run = _Run(replace(DEFAULT_WORLD, geography="us_states", language_profile="", city_profile=""), {}, 0)
        self.assertEqual(run.R, 50)
        self.assertAlmostEqual(sum(run.weight), run.N, places=6)


class Legislature(unittest.TestCase):
    """Besley and Coate's common pool: coalition members overspend, the rest get nothing."""

    def test_coalition_overspends_and_others_get_nothing(self):
        from tiebout.model import _Run
        w = world(Domain("a", heterogeneity=0.1, within=0.0), move_share=0.0, national_overhead=0.0)
        run = _Run(w, {"a": Policy("legislature")}, 0)
        residents = [[i for i, r in enumerate(run.region) if r == k] for k in range(run.R)]
        p = run.region_state(residents)[0][-1]
        zero = sum(v == 0 for v in p)
        self.assertGreater(zero, 0)
        self.assertLess(zero, run.R)
        # The planner's level for a median taste of 0.5 is 0.5; members ask for far more.
        self.assertTrue(all(v > 0.5 for v in p if v > 0))

    def test_legislature_does_worse_than_a_planner_setting_one_level(self):
        w = world(Domain("a", heterogeneity=0.05, within=0.05), move_share=0.0)
        self.assertLess(simulate(w, {"a": Policy("legislature")}, 0).welfare,
                        simulate(w, {"a": Policy("central", 0.5)}, 0).welfare)
