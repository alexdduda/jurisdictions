# How these findings compare with published work

Each finding of this project next to the closest published evidence. "Agrees"
means the published work reaches the same conclusion by a different method;
"differs" says where and why. Sources were read at least as abstracts on two
independent sites (publisher or repository, plus an index or mirror) unless
noted. Checked November 2026. None of these authors has reviewed this project.

| this project finds | closest published evidence | relation |
|---|---|---|
| Canadians disagree far more within provinces than provinces disagree with each other (between-province spread is 8% to 24% of within-province spread, 2019 Canadian Election Study) | Environics Institute, *Confederation of Tomorrow 2020*: on the economy versus the environment, no option had a majority and "this division exists within each province", not between regions (report; Maclean's piece by the authors) | Agrees, different survey and question. The same survey series (2019) found provincial differences larger than urban-rural ones on lists of concerns, which this project does not test |
| Where provinces differ, costs explain it: emissions per person vs. carbon-tax support, r = -0.82 | No published Canadian estimate of this exact correlation was found | New; reproducible from public data (VERIFICATION.md) |
| Canadians move for income, not services | Day and Winer, *Interregional Migration and Public Policy in Canada* (McGill-Queen's, 2012) and *International Tax and Public Finance* 13(5), 2006: policy-induced migration, 1974-1996 tax-file data, is real but small next to wages and employment; political and economic shocks (Quebec in the 1970s, the 1992 cod moratorium) matter more | Agrees, with far better data than this project's provincial panel |
| For climate, a carbon price keeps 99% of the attainable gain; one uniform national quantity standard keeps 44% | Canada's Ecofiscal Commission, *Bridging the Gap* (2019): carbon pricing is the lowest-cost way to meet the targets; a well-designed set of *flexible* regulations performs almost as well; regulation- and subsidy-heavy paths cost more (Commission's annual report; CBC and Globe and Mail coverage) | Agrees on the ranking. The project's standard is uniform and inflexible, which is why it does worse than Ecofiscal's flexible regulations |
| Redistribution belongs at the national level (98% of sampled worlds, even with nobody moving) | Feldstein and Wrobel, "Can state taxes redistribute income?", *J. Public Econ.* 68(3), 1998: US states cannot redistribute because gross wages adjust within a few years. The textbook assignment (Musgrave; Oates 1972) says the same | Agrees on the answer by a different route: Feldstein and Wrobel rely on mobility; this project finds it even without mobility, because a province's own redistribution is limited by its narrower tax base and cost of funds |
| Equalization is the best fixed rule for schools and transit, in a version that also takes from richer regions (no clear winner) | Smart, *Canadian J. Econ.* 31(1), 1998, and "Raising taxes through equalization", 40(4), 2007: capacity equalization changes provincial tax incentives and can offset deadweight loss | Related, not the same question: Smart studies the incentive effects of Canada's actual formula, which this project does not model |
| On US data, one of six verdicts matches the US arrangement (national redistribution), schools partly; on Australian data, two of six (national redistribution, matching grants for health). Both get a national carbon price | Hoxby, "All School Finance Equalizations Are Not Created Equal", *Quarterly J. Econ.* 116(4), 2001 (NBER w6792): US school-finance equalization happens within states, between districts; schemes that level spending down can leave even poor districts worse off, and achievement effects are weak | Partly agrees: the model's equalization tops up poorer places without capping the rest, the kind Hoxby finds raises spending; she shows the design decides whether it helps |
| Schools: provincial control (with equalization) beats one national standard | Oates (1972) decentralization theorem; Besley and Coate, *J. Public Econ.* 87(12), 2003: with benevolent government the case for decentralization weakens, and it rests on political economy (conflict over shared costs) and on spillovers versus taste differences | Consistent with Oates. Besley and Coate's legislature is now one of the rules: regional delegates setting a national level paid for by everyone. As they predict, it overspends; it is the worst rule in every area, far worse than a uniform national level |
| Transit: provinces and their cities; a national network would need to save about 10%, and US bus agencies' cost per vehicle-hour rises with size (elasticity +0.08 to +0.14, National Transit Database 2023-2024) | Horak, *Governing Public Transit in Canada: A Primer* (Western University, 2025): transit is a municipal responsibility in most provinces, with many governance models. Eidelman, Forman and Slack, IMFG *Who Does What* No. 6 (2023), on the municipal role in transportation | Agrees with how Canada actually assigns it; those works are descriptive and don't estimate the welfare trade-off |
| Many cities (this update): see "Many cities per province" below | Ahrend, Farchy, Kaplanis and Lembcke, "What makes cities more productive?" (OECD Regional Development WP 2014/05; LSE SERC DP 178): twice as many municipalities in a metropolitan area goes with about 6% lower productivity, an effect almost halved where a metropolitan governance body exists. Germany, Mexico, Spain, UK, US | Complementary: this project's "city" is already the whole metropolitan area (the OECD's governance body), so it models the decision that body makes, not the fragmentation it fixes |
| Backtest: with 1986-1995 data the model still says redistribution belongs nationally; Canada moved the other way in 1996 (CHST) | Provincial social-services spending afterwards fell from 4.4% to 3.4% of GDP and spread out (this project's FMS series); the 1995 budget cuts and the late-1990s recovery also explain part of it | Consistent with the model's prediction for provincial choice, not proof of it |
| A carbon price passes on real welfare but not as voters see it; the best passable rule is a quantity floor | Mildenberger, Lachapelle, Harrison and Stadelmann-Steffen, *Nature Climate Change* 12 (2022): low awareness and underestimation of Canada's rebates, and rebate information did not raise support. The consumer charge was set to zero on April 1, 2025, while industrial pricing stayed | Agrees; the textbook argument that hidden costs (regulation) pass more easily than visible ones (taxes). Bill C-4 repealed the consumer charge in law on 12 March 2026, keeping industrial pricing. But the charge survived the 2019 and 2021 elections; in 13 hand-picked votes and elections, prices that ended did so when a party pledged to repeal won office or the governing party gave up, which the model has no parties to capture |
| Political layer: starting from today, with loss aversion, visible payments, attachment, the constitution, repeal and fiscal crises, today's climate arrangement stays in every sampled world; visible payments alone explain it | Brown, Imai, Vieider and Camerer, "Meta-analysis of empirical estimates of loss aversion", *J. Econ. Literature* 62(2), 2024: mean 1.955, 95% interval 1.82 to 2.10, 607 estimates. Mildenberger et al. (2022), above | Agrees with the 2025-2026 repeal; the model's loss-aversion range is that interval |
| The 1996 block grant followed a fiscal crisis; crises cut Ottawa's grants | Reference re Canada Assistance Plan (B.C.), [1991] 2 SCR 525: Ottawa may cap its own cost-sharing payments without provincial consent. Library of Parliament PRB 98-3E: the 1995 budget's CHST cut transfers by about 15% (cash by about 40%) | Agrees; the political layer samples a 30% to 60% chance of such a crisis per decade |
| Constitutional limits: Ottawa can set minimum carbon-price stringency and environmental prohibitions alone | Reference re Greenhouse Gas Pollution Pricing Act, 2021 SCC 11 (6-3); R. v. Hydro-Québec, [1997] 3 SCR 213 (5-4) | Used as the model's legal routes; a uniform price displacing stricter provincial ones goes beyond what was upheld, so it is treated as needing an amendment (an interpretation, not a ruling) |
| The political layer says a visible carbon price almost never survives an election | World Bank Carbon Pricing Dashboard: 0 of 34 national carbon taxes outside Canada abolished in 497 combined years; 11 of 13 abolished prices are Canadian | Contradicts the layer as a general account (`validation/carbon_price_survival.py`) |
| Australia: the model picks a national carbon price | Australia priced carbon from July 2012 and repealed it in July 2014; large emitters now face the Safeguard Mechanism | The welfare model differs, as in Canada. The political layer (`validation/australia_politics.py`) says repeal, then a national standard, as happened; weak evidence, since the history was known and the second follows from the first. Taken at face value it would also predict the end of British Columbia's carbon tax (2008-2025) and Sweden's (since 1991), which lasted |
| National redistribution has concentrated losers: Ontario and Alberta are worse off in about three quarters of sampled worlds | Alberta's 2021 referendum: 61.7% voted to remove equalization from the Constitution (Elections Alberta) | Agrees on where opposition comes from |
| Utilitarian totals can't see concentrated minorities | Charter s. 23 and the constitutional history of s. 93 (VERIFICATION.md) | A limit acknowledged, not a finding to compare |

## Directly comparable studies that do not exist (as far as found)

No published study was found that scores Canada's division of powers across
several policy areas with one calibrated model and a regret-based robustness
criterion. The closest in spirit:

- Alesina and Spolaore, *The Size of Nations* (MIT Press, 2003): the same
  trade-off between scale economies and heterogeneity of preferences, applied
  to country borders rather than to policy assignment.
- Hooghe, Marks and Schakel, Regional Authority Index (96 countries,
  1950-2018): measures how much authority regions *have*, not how much they
  *should* have. A natural benchmark for a cross-country version.

## What would make a fair comparison

Two numbers the page flags as deciding verdicts are the marginal cost of public
funds at each level of government and transit network scale economies. For the
first, Dahlby and Ferede (C.D. Howe Working Paper, March 2011, table 6) do give a
same-year, same-method pair for 2006: federal 1.71 (corporate), 1.17 (personal) and
1.11 (sales); provincial 1.45 to 3.85 (personal) and 1.00 to 1.21 (sales). An
earlier version of this file wrongly said no matched pair existed. They conclude
Ottawa raises money much more cheaply. This project's ratio differs because
income that moves to another province is still taxed there: Canada loses only
the difference in rates, and Ottawa loses federal revenue when a province's
rate drives income away. Milligan and Smart (IRPP, 2015) set out this accounting
(no vertical externality if the income reappears elsewhere; the receiving
province gains revenue) and say they cannot estimate these indirect effects. On
that accounting the ratio is 1.01 to 1.15 for Canada, more if moved income goes
to low-tax Alberta, and provinces acting on their own revenue see money as
cheaper than it is in most cases (the horizontal externality pushes them to
spend less, the vertical one to spend more, and the second is larger here). Even
that small premium moves schools and transit, and with Alberta as a destination
the environment and health, to a foundation grant (README, "Income that moves
between provinces"). For the second, only US data were found.
