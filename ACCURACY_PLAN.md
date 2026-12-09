# Plan: replace the remaining assumptions with measurements

Each stage names an assumption, the source that could replace it, how it
enters the model, and the test that must pass before moving on. A stage ends
with `python3 -m pytest tests`, the affected reruns, a VERIFICATION.md row
(Confirmed, Computed or Not verified), a rebuilt page and a commit. If no
source settles a number, the range stays and the stage records what was tried.

Status: [x] done, [ ] to do, [~] tried, range kept.

## 0. Measured costs of funds [x]

- Each level's own tax mix, corporate shifting, moved income going where
  leavers went (table 17-10-0045-01), one cost per real province, provinces
  acting on their own revenue (`validation/measured_costs.py`).
- Test: equal per-province costs reproduce the uniform run exactly (unit
  test); measured order follows `geography.PROVINCES`.
- Page: finding 6, short answer, § 8 table; correct the "slightly dearer" claim.

## 1. Ottawa's cost of raising a dollar, and the elasticity of taxable income [x] 0.28 to 0.64 (median 0.45); schools and health a foundation grant under either schedule

- Now: ETI 0.1 to 0.4 for everyone; Ottawa's extra cost either computed from
  that (0.08 to 0.65) or the published 0.2 to 1.9. The environment and health
  verdicts turn on this.
- Source: PBO 2024 elasticities by bracket (0.1 for most, 0.2 for the fourth
  bracket, more at the top) weighted by the income each bracket holds (CRA final
  T1 statistics, or Statistics Canada high-income tables).
- Method: federal and provincial excess cost from a proportional rate increase,
  bracket by bracket; replace the flat ETI draw.
- Test: a single bracket reproduces the current formula; a flat 0.1 everywhere
  reproduces the low end; result compared with Dahlby and Ferede's 2.86.

## 2. Equalization in the provinces' own cost [x] modelled (lag, fixed GDP envelope, sales base, Ontario both ways); it decides the environment (with it: equalization both ways or a matching grant; without: national standard); cap still to check (10.1)

- Now: provinces count income they lose as lost; receiving provinces get part
  of it back through equalization (Smart's tax-back effect).
- Source: Finance Canada 2025-26 equalization entitlements and the formula's
  national average rates.
- Method: for receiving provinces, own cost falls by the equalization offset.
- Test: zero offset reproduces stage 0; non-receiving provinces unchanged.

## 3. Share of a province's lost income that moves elsewhere [~ a second estimate (about 75%) seen only in a search summary; range kept]

- Now: 34% to 83% from Dahlby and Ferede's regressions (weak federal term).
- Source: other Canadian estimates (Milligan and Smart province-level
  responses; Mintz and Smart on corporate shifting).
- Test: the range only narrows when a second estimate agrees.

## 4. Health: scale and spillover [scale measured: 0 to 1.5%; spillover not found]

- Now: national purchasing saves 0% to 10%; spillover 0% to 15%. Both assumed.
- Sources: pan-Canadian Pharmaceutical Alliance reported savings against drug
  spending (scale); CIHI out-of-province hospital stays (spillover).
- Test: rerun health; report whether the verdict moves.

## 5. Environment spillover by part [~ air-quality attribution consistent with the range; no interprovincial measure]

- Now: spending shares measured, each part's spillover assumed (10% to 31% overall).
- Sources: share of each province's air pollution deposited elsewhere (ECCC
  transboundary work), share of drainage areas crossing provincial borders.
- Test: rerun environment.

## 6. Transit [~ urban premium: no survey question found]

- Now: scale from US data; city residents' extra demand 10% to 50% assumed;
  metro spillover 0% to 20%.
- Sources: Canadian transit operating data (Statistics Canada urban transit
  tables); census commuting mode shares inside and outside metro areas.
- Test: rerun transit.

## 7. Political layer [~ rebate paper paywalled; open copy not readable]

- Now: carbon rebate noticed 0 to 0.6; identity cost scale 0 to 1; how far each
  rule puts Ottawa in charge (INTRUSION) assumed.
- Sources: Mildenberger et al. 2022 survey figures; election-study attachment
  and "which government should handle" questions.
- Test: rerun politics and political realities.

## 8. Schools content [~ searched: enrolment intentions measured (about two-thirds of minority parents choose minority-language schools, Statistics Canada 2022), but nothing on curriculum weight; ranges kept]

- Curriculum weight and minority-language accommodation have no measurement
  found so far; the plan is to search once and keep wide ranges if nothing exists.

## 9. Promote the measured run to the headline [ ]

- Run every area on the ten real provinces with the measured costs; rerun the
  thresholds, watch list, horizons, feasibility and politics that read it.
- Test: full test suite; page sections agree with the headline.

## 10. Remaining work, and how you can help

Each step names what is missing, what would settle it, the test, and what only
you can do. Steps marked "me" need nothing from you.

| # | Gap | What would settle it | Test before it counts | How you can help |
|---|---|---|---|---|
| 10.1 | Equalization fiscal capacity cap, and which provinces sit at it | Finance Canada's 2025-26 equalization calculation tables (entitlement before and after the cap, by province) | Cap on or off changes no non-receiver; totals match the $26.2 billion envelope | If you can get the tables (Finance publishes them to provinces; some appear in provincial budget papers), send the file |
| 10.2 | How much carbon rebate voters notice (0 to 0.6) | Mildenberger et al. 2022, *Nature Climate Change* 12: perceived vs actual rebate | Politics rerun; carbon-price verdict reported with the new range | Download the PDF through a library or institutional login and put it in the repo's `data/raw/papers/` (not committed); I read it locally |
| 10.3 | Share of lost provincial income that moves to another province (34% to 83%) | Milligan and Smart, CESifo WP 7043 (shifting is about three-quarters of the top response, per a search summary) | Range narrows only if the paper's interval sits inside it | Same: a PDF copy from cesifo.org or your library (the site shows me a bot check, which I won't get around) |
| 10.4 | Environmental spillover between provinces (10% to 31%) | A source-receptor study tracing each province's emissions (ECCC's air-quality modelling, or Stevens et al. 2024 for Quebec) | Environment rerun | A PDF of Stevens et al. 2024 (*Environmental Science: Advances*) or contact with ECCC for source-receptor matrices |
| 10.5 | Out-of-province health care (spillover 0 to 15%) | CIHI's interprovincial hospital data, or provincial reciprocal-billing totals | Health rerun | CIHI's site search doesn't work for me; a link to the right CIHI page or a download from it |
| 10.6 | How much more city residents want transit (10% to 50%) | A survey with transit spending preferences and an urban/rural marker (CES 2021, Vote Compass, or Angus Reid) | Transit rerun | Tell me if you have access to CES 2021 or other survey microdata; I can fetch CES 2021 from Dataverse if you approve the download |
| 10.7 | How far each rule puts Ottawa in charge, and identity cost | Expert coding or survey questions on "which government should handle" each area | Political realities rerun | Your judgement: review the INTRUSION table in `validation/political_realities.py` and say where it's wrong |
| 10.8 | School curriculum cost for minority-language communities | Statistics Canada's 2022 minority-language survey (enrolment intentions) as a bound | Schools rerun | Approve downloading the survey's public tables |
| 10.9 | One-service-at-a-time funding (real equalization covers everything) | Model change: one general transfer across areas (me) | Equal to today's result when only one area has a gap | Nothing |
| 10.10 | Time mismatch (2023 incomes, 2025 rates) | 2024 CRA table 2 when published (me) | Totals change by under 5% | Nothing |
| 10.11 | Verdicts with no clear winner (schools, transit, health) | More seeds and worlds on the areas that swap (me; about 8 hours of computing) | Winner stable across seed sets | Keep the Mac plugged in with the lid open during long runs |
| 10.12 | Headline still from the main run | Stage 9, once the runs above settle (me) | Full test suite; page sections agree | Decide whether the page should lead with the measured run if its verdicts still depend on which elasticities are used |

## Downloads this plan may need

Each needs the user's approval before it is fetched: CRA or Statistics Canada
income-by-bracket tables (stage 1), Finance Canada equalization figures if not
readable as a web page (stage 2), CIHI or Statistics Canada tables (stages 4
and 6).
