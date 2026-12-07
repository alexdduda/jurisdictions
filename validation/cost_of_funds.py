"""The cost of raising a dollar, federal and provincial, on one basis.

The model's verdicts for schools and the environment turn on the ratio of the
provincial to the federal excess cost of raising a dollar (marginal cost of
public funds minus one). Published estimates either mix years and methods
(0.24 to 1.51, straddling both flip points) or, where matched (Dahlby and Ferede
2011, below), take the province's own point of view. This computes both levels for the same year (2025), the same tax
(personal income tax) and the same formula.

Same base, same formula. In each province, Ottawa and the province tax the
same income at a combined marginal rate T. Raising either rate by a point
costs taxpayers the same, and taxable income falls by the same amount, so the
revenue lost to all of Canada's governments together is the same whichever
level raised the rate:

    MCF(T) = 1 / (1 - e * T / (1 - T))

with e the elasticity of taxable income to the net-of-tax rate (1 - T). A
federal increase applies in every province, so its MCF averages the
provinces' (weighted by taxable income); a provincial increase applies at its
own T. Socially, then, the two differ only because combined rates differ
across provinces.

From a province's own point of view, income that moves or is reported in
another province is lost too, and the fall in federal revenue isn't its
problem. That "own view" uses Milligan and Smart's provincial elasticity for
top earners (0.664, which includes shifting between provinces) on the
province's rate alone. The model's welfare should use the social cost; the
own view is reported as an upper bound for what provinces act on.

The social cost above lets no income move between provinces. `income_shifting`
lets a share of the response move, taxed in the receiving province, so Canada
loses only the difference in rates. An earlier version framed the choice as
counting moved income as all lost or all kept; neither is right.

Inputs:
  * 2025 rates: CRA "Tax rates and income brackets" (federal 14.5% blended for
    2025, provinces except Quebec); Revenu Quebec 2025 rates; Quebec
    abatement 16.5% of basic federal tax (Department of Finance); Ontario
    surtax 20% over $5,710 and 36% over $7,307 of basic Ontario tax (EY,
    TaxTips). Credits other than the basic personal amount are ignored.
  * Elasticity e: 0.1 to 0.4 (assumption, see VERIFICATION.md).
  * Weights: provincial taxable income approximated by population times
    average market income, 2024 (tables 17-10-0009, 11-10-0190).

Sales and corporate taxes (`all_taxes` in the output):
  * A sales tax point and an income tax point reduce what an hour's work buys in
    the same way, so both use the formula above with the wedge
    1 - (1 - T) / (1 + c s): T the income tax rate, s the combined sales tax
    rate, c the share of spending it covers (0.5 to 1, an assumption). Rates:
    CRA GST/HST calculator, 1 April 2025.
  * Corporate tax: same formula on the combined federal (15%) and provincial
    general rate (TaxTips, 2025; one secondary source), elasticity 0.4 to 1.2.
    0.8 is what reproduces Dahlby and Ferede's federal corporate MCF of 1.71 at
    the 2006 combined rate of about 34% (the rate is from memory).
  * Like for like compares each level raising the same tax. Own mix compares
    each level raising a dollar with its own shares of the three taxes: federal
    from the Fiscal Reference Tables (2024-25), provincial corporate share 15% to
    25% (Ontario 20% in 2023-24, British Columbia 23% in 2024-25 and 18% in
    2025-26, from their 2025 budgets; Quebec's and Alberta's were not found).

Dahlby and Ferede (C.D. Howe Working Paper, March 2011, table 6) do estimate both
levels for one year (2006) and one method: federal 1.71 corporate, 1.17 personal,
1.11 sales; provincial personal 1.45 (Alberta) to 3.85 (Quebec), sales 1.00 to
1.21. Their provincial figures treat income that moves to another province as
lost, and leave out what a provincial rate costs Ottawa; they read the result as
Ottawa raising money much more cheaply. Counting what the receiving province
collects (income_shifting) gives a ratio a little above 1, not far above it.

    python3 validation/cost_of_funds.py      # writes validation/cost_of_funds.json
"""

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import tiebout.canada as ca  # noqa: E402

INF = float("inf")
FEDERAL = [(57_375, 0.145), (114_750, 0.205), (177_882, 0.26), (253_414, 0.29), (INF, 0.33)]
PROVINCIAL = {
    "Newfoundland and Labrador": [(44_192, .087), (88_382, .145), (157_792, .158), (220_910, .178), (282_214, .198),
                                  (564_429, .208), (1_128_858, .213), (INF, .218)],
    "Prince Edward Island": [(33_328, .095), (64_656, .1347), (105_000, .166), (140_000, .1762), (INF, .19)],
    "Nova Scotia": [(30_507, .0879), (61_015, .1495), (95_883, .1667), (154_650, .175), (INF, .21)],
    "New Brunswick": [(51_306, .094), (102_614, .14), (190_060, .16), (INF, .195)],
    "Quebec": [(53_255, .14), (106_495, .19), (129_590, .24), (INF, .2575)],
    "Ontario": [(52_886, .0505), (105_775, .0915), (150_000, .1116), (220_000, .1216), (INF, .1316)],
    "Manitoba": [(47_564, .108), (101_200, .1275), (INF, .174)],
    "Saskatchewan": [(53_463, .105), (152_750, .125), (INF, .145)],
    "Alberta": [(60_000, .08), (151_234, .10), (181_481, .12), (241_974, .13), (362_961, .14), (INF, .15)],
    "British Columbia": [(49_279, .0506), (98_560, .077), (113_158, .105), (137_407, .1229), (186_306, .147),
                         (259_829, .168), (INF, .205)],
}
QUEBEC_ABATEMENT = 0.165
ONTARIO_SURTAX = ((5_710, 0.20), (7_307, 0.36))
ONTARIO_BASIC_CREDIT = 12_747 * 0.0505  # basic personal amount 2025 at the lowest rate
INCOMES = (60_000, 100_000, 150_000)  # where most of the marginal revenue comes from
ELASTICITY = (0.1, 0.25, 0.4)
OWN_VIEW_ELASTICITY = 0.664  # Milligan and Smart (2015), top 1%, includes interprovincial shifting


def marginal(schedule, y):
    return next(rate for top, rate in schedule if y <= top)


def tax(schedule, y):
    out, low = 0.0, 0.0
    for top, rate in schedule:
        out += rate * max(0.0, min(y, top) - low)
        low = top
        if y <= top:
            break
    return out


def rates(p, y):
    """(federal marginal rate as applied in p, provincial marginal rate) at income y."""
    fed = marginal(FEDERAL, y) * (1 - QUEBEC_ABATEMENT if p == "Quebec" else 1)
    prov = marginal(PROVINCIAL[p], y)
    if p == "Ontario":
        basic = tax(PROVINCIAL[p], y) - ONTARIO_BASIC_CREDIT
        prov *= 1 + sum(s for threshold, s in ONTARIO_SURTAX if basic > threshold)
    return fed, prov


def mcf(e, t):
    return 1 / (1 - e * t / (1 - t))


def weights():
    ca.YEARS = ["2024"]
    pop = ca.population()
    income = {}
    for r in ca.rows("11100190.csv"):
        if (r["GEO"] in ca.PROVINCES and r["REF_DATE"] == "2024"
                and r["Economic family type"] == "Economic families and persons not in an economic family"
                and r["Income concept"] == "Average market income"):
            income[r["GEO"]] = ca.value(r)
    w = {p: pop[(p, "2024")] * income[p] for p in ca.PROVINCES}
    total = sum(w.values())
    return {p: v / total for p, v in w.items()}


SALES = {"Newfoundland and Labrador": .15, "Prince Edward Island": .15, "Nova Scotia": .14, "New Brunswick": .15,
         "Quebec": .14975, "Ontario": .13, "Manitoba": .12, "Saskatchewan": .11, "Alberta": .05, "British Columbia": .12}
CORPORATE = {"Newfoundland and Labrador": .15, "Prince Edward Island": .15, "Nova Scotia": .14, "New Brunswick": .14,
             "Quebec": .115, "Ontario": .115, "Manitoba": .12, "Saskatchewan": .12, "Alberta": .08, "British Columbia": .12}
FEDERAL_CORPORATE = 0.15
FEDERAL_REVENUE = {"personal": 234_319, "corporate": 96_954, "gst": 52_503}  # $ million, 2024-25
SALES_COVERAGE, CORPORATE_ELASTICITY, PROVINCIAL_CORPORATE_SHARE = (0.5, 1.0), (0.4, 0.8, 1.2), (0.15, 0.20, 0.25)


def federal_mcf(e, combined, fw):
    return sum(fw.values()) / sum(fw[p] * (1 - e * combined[p] / (1 - combined[p])) for p in ca.PROVINCES)


def all_taxes(w) -> dict:
    """Provincial/federal excess-cost ratios with sales and corporate taxes: same tax at each level, and each level's mix."""
    fw = {p: w[p] * (1 - QUEBEC_ABATEMENT if p == "Quebec" else 1) for p in ca.PROVINCES}
    fed_share = FEDERAL_REVENUE["corporate"] / sum(FEDERAL_REVENUE.values())
    same, corp, mix = [], [], []
    tc = {p: FEDERAL_CORPORATE + CORPORATE[p] for p in ca.PROVINCES}
    for e in ELASTICITY:
        for y in INCOMES:
            for c in SALES_COVERAGE:
                t = {p: 1 - (1 - sum(rates(p, y))) / (1 + c * SALES[p]) for p in ca.PROVINCES}
                f, pr = federal_mcf(e, t, fw) - 1, {p: mcf(e, t[p]) - 1 for p in ca.PROVINCES}
                same.append({p: pr[p] / f for p in pr})
                for ec in CORPORATE_ELASTICITY:
                    fc, pc = federal_mcf(ec, tc, w) - 1, {p: mcf(ec, tc[p]) - 1 for p in ca.PROVINCES}
                    corp.append({p: pc[p] / fc for p in pc})
                    for k in PROVINCIAL_CORPORATE_SHARE:
                        mix.append({p: ((1 - k) * pr[p] + k * pc[p]) / ((1 - fed_share) * f + fed_share * fc) for p in pr})

    def summary(rows):
        flat, canada = [v for r in rows for v in r.values()], [sum(w[p] * r[p] for p in r) for r in rows]
        return {"min": round(min(flat), 3), "max": round(max(flat), 3), "weighted_min": round(min(canada), 3),
                "weighted_max": round(max(canada), 3)}

    return {"personal_or_sales_like_for_like": summary(same), "corporate_like_for_like": summary(corp),
            "like_for_like": summary(same + corp), "own_mix": summary(mix),
            "federal_corporate_share": round(fed_share, 3)}


MOVED_SHARE = (0.34, 0.6, 0.83)  # part of a province's base response that moves to other provinces
MAX_ELASTICITY = 0.70            # total (real plus moved): Milligan and Smart 0.664 for the top 1%, Dahlby and Ferede 0.70
MAX_RATIO = 10.0


def income_shifting(w) -> dict:
    """What a province's tax dollar costs Canada, and what it costs as the province sees it, relative to a federal dollar.

    Of a provincial rate's effect on the base, a share moves to other provinces
    and is taxed there; only the difference in combined rates is lost. Shares
    from Dahlby and Ferede's regressions with both levels' rates (one minus
    federal over provincial effect): personal 0.34 (table 4 col. 4, federal
    effect insignificant) and 0.83 (col. 5); corporate 0.42 and 0.65 (table 3
    cols. 2 and 3). Moved income goes to the average of the other provinces, or to
    Alberta, the lowest-tax one. The province's own view counts its own
    revenue only: income that moves is lost, and what Ottawa loses is ignored
    (equalization, which refunds recipients part of a lost base, is left out).
    `all_lost` treats every dollar moved as lost to Canada, for comparison.
    """
    fw = {p: w[p] * (1 - QUEBEC_ABATEMENT if p == "Quebec" else 1) for p in ca.PROVINCES}
    cases, canada, dropped = {"social_only": [], "both_views": [], "all_lost": []}, {"social": [], "own": [], "all_lost": []}, 0
    detail = []
    for er in ELASTICITY:
        for s in MOVED_SHARE:
            es = er * s / (1 - s)
            if er + es > MAX_ELASTICITY:
                dropped += 1
                continue
            for y in INCOMES:
                for c in SALES_COVERAGE:
                    t = {p: 1 - (1 - sum(rates(p, y))) / (1 + c * SALES[p]) for p in ca.PROVINCES}
                    f = federal_mcf(er, t, fw) - 1
                    for dest in ("average", "Alberta"):
                        row = {"social": {}, "own": {}, "all_lost": {}}
                        for p in ca.PROVINCES:
                            other = (t["Alberta"] if dest == "Alberta" and p != "Alberta"
                                     else sum(w[q] * t[q] for q in ca.PROVINCES if q != p) / (1 - w[p]))
                            cost = lambda loss: min((1 / (1 - loss) - 1) / f, MAX_RATIO) if loss < 1 else MAX_RATIO
                            row["social"][p] = cost((er * t[p] + es * (t[p] - other)) / (1 - t[p]))
                            row["own"][p] = cost((er + es) * rates(p, y)[1] / (1 - t[p]))
                            row["all_lost"][p] = cost((er + es) * t[p] / (1 - t[p]))
                            n = max(1, round(w[p] * 20))  # weight provinces by taxable income
                            cases["social_only"] += [(row["social"][p], row["social"][p])] * n
                            cases["both_views"] += [(row["social"][p], row["own"][p])] * n
                            cases["all_lost"] += [(row["all_lost"][p], row["all_lost"][p])] * n
                        avg = {k: sum(w[p] * row[k][p] for p in w) for k in row}
                        for k in row:
                            canada[k].append(avg[k])
                        detail.append({"real_elasticity": er, "moved_share": s, "income": y, "sales_coverage": c, "destination": dest,
                                       "federal_excess": round(f, 4), **{k: round(v, 4) for k, v in avg.items()}})
    return {"canada": {k: [round(min(v), 3), round(sorted(v)[len(v) // 2], 3), round(max(v), 3)] for k, v in canada.items()},
            "dropped_above_max_elasticity": dropped,
            # One cost stands for all provinces in the model, so the country's average is the case to draw;
            # drawing one province's cost for everyone ("cases") is a stress test.
            "canada_cases": detail,
            "cases": {k: [[round(max(a, 0.0), 4), round(max(b, 0.0), 4)] for a, b in sorted(v)] for k, v in cases.items()}}


def main() -> dict:
    w = weights()
    out = {"incomes": INCOMES, "elasticities": ELASTICITY, "combined_rates": {}, "by_elasticity": {}}
    for y in INCOMES:
        out["combined_rates"][str(y)] = {p: round(sum(rates(p, y)), 4) for p in ca.PROVINCES}
    ratios_all = []
    for e in ELASTICITY:
        rows = {}
        for y in INCOMES:
            combined = {p: sum(rates(p, y)) for p in ca.PROVINCES}
            # A federal point raises taxpayers' cost by the federal share actually paid (abated in Quebec).
            fed_weight = {p: w[p] * (1 - QUEBEC_ABATEMENT if p == "Quebec" else 1) for p in ca.PROVINCES}
            fed_cost = sum(fed_weight.values())
            fed_revenue = sum(fed_weight[p] * (1 - e * combined[p] / (1 - combined[p])) for p in ca.PROVINCES)
            fed_mcf = fed_cost / fed_revenue
            excess_fed = fed_mcf - 1
            prov = {p: mcf(e, combined[p]) for p in ca.PROVINCES}
            ratio = {p: (prov[p] - 1) / excess_fed for p in ca.PROVINCES}
            own = {p: 1 / (1 - OWN_VIEW_ELASTICITY * rates(p, y)[1] / (1 - combined[p])) for p in ca.PROVINCES}
            rows[str(y)] = {
                "federal_mcf": round(fed_mcf, 3),
                "provincial_mcf": {p: round(v, 3) for p, v in prov.items()},
                "ratio": {p: round(v, 3) for p, v in ratio.items()},
                "own_view_mcf": {p: round(v, 3) for p, v in own.items()},
            }
            ratios_all += list(ratio.values())
        out["by_elasticity"][str(e)] = rows
    # Population-weighted ratio (what a Canadian on average faces) and the full spread.
    weighted = [sum(w[p] * out["by_elasticity"][str(e)][str(y)]["ratio"][p] for p in ca.PROVINCES)
                for e in ELASTICITY for y in INCOMES]
    out["social_ratio"] = {"min": round(min(ratios_all), 3), "max": round(max(ratios_all), 3),
                           "weighted_min": round(min(weighted), 3), "weighted_max": round(max(weighted), 3)}
    own_excess = [out["by_elasticity"]["0.25"][str(y)]["own_view_mcf"][p] - 1 for y in INCOMES for p in ca.PROVINCES]
    out["own_view_ratio_at_e_0.25"] = {
        "min": round(min(own_excess) / max(out["by_elasticity"]["0.25"][str(y)]["federal_mcf"] - 1 for y in INCOMES), 3),
        "max": round(max(own_excess) / min(out["by_elasticity"]["0.25"][str(y)]["federal_mcf"] - 1 for y in INCOMES), 3),
    }
    out["weights"] = {p: round(v, 4) for p, v in w.items()}
    out["all_taxes"] = all_taxes(w)
    out["income_shifting"] = income_shifting(w)
    print(json.dumps({k: v for k, v in out["income_shifting"].items() if k != "cases"}, indent=1))
    print(json.dumps(out["all_taxes"], indent=1))
    (ROOT / "validation" / "cost_of_funds.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: out[k] for k in ("social_ratio", "own_view_ratio_at_e_0.25")}, indent=1))
    for y in INCOMES:
        print(y, out["combined_rates"][str(y)])
        print("   ratio e=0.25", out["by_elasticity"]["0.25"][str(y)]["ratio"], "fed", out["by_elasticity"]["0.25"][str(y)]["federal_mcf"])
    return out


if __name__ == "__main__":
    main()
