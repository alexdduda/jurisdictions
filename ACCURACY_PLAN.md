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

## 1. Ottawa's cost of raising a dollar, and the elasticity of taxable income [computed; runs pending]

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

## 2. Equalization in the provinces' own cost [computed; runs pending]

- Now: provinces count income they lose as lost; receiving provinces get part
  of it back through equalization (Smart's tax-back effect).
- Source: Finance Canada 2025-26 equalization entitlements and the formula's
  national average rates.
- Method: for receiving provinces, own cost falls by the equalization offset.
- Test: zero offset reproduces stage 0; non-receiving provinces unchanged.

## 3. Share of a province's lost income that moves elsewhere [ ]

- Now: 34% to 83% from Dahlby and Ferede's regressions (weak federal term).
- Source: other Canadian estimates (Milligan and Smart province-level
  responses; Mintz and Smart on corporate shifting).
- Test: the range only narrows when a second estimate agrees.

## 4. Health: scale and spillover [scale measured: 0 to 1.5%; spillover not found]

- Now: national purchasing saves 0% to 10%; spillover 0% to 15%. Both assumed.
- Sources: pan-Canadian Pharmaceutical Alliance reported savings against drug
  spending (scale); CIHI out-of-province hospital stays (spillover).
- Test: rerun health; report whether the verdict moves.

## 5. Environment spillover by part [ ]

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

## 8. Schools content [~ expected]

- Curriculum weight and minority-language accommodation have no measurement
  found so far; the plan is to search once and keep wide ranges if nothing exists.

## 9. Promote the measured run to the headline [ ]

- Run every area on the ten real provinces with the measured costs; rerun the
  thresholds, watch list, horizons, feasibility and politics that read it.
- Test: full test suite; page sections agree with the headline.

## Downloads this plan may need

Each needs the user's approval before it is fetched: CRA or Statistics Canada
income-by-bracket tables (stage 1), Finance Canada equalization figures if not
readable as a web page (stage 2), CIHI or Statistics Canada tables (stages 4
and 6).
