# Case: anonymized sample statement, small employer 401(k) plan

This is the worked case for Fee Drag and the test run for its
Definition of Done: one anonymized sample statement runs end to end,
from statement inputs to fee drag, Monte Carlo distribution,
sensitivity, switch plan, and sponsor letter.

The participant is invented and anonymized. Age, salary, balances, and
the contribution split are sample figures chosen for this test; they
are not a real person, and no employer internal data is used anywhere
in this project. The fund names, tickers, and expense ratios are real
public figures, each sourced below with its date.

## The saver (short survey inputs)

| Input | Value |
| --- | --- |
| Age | 38 |
| Retirement age | 67 (29 years) |
| Current salary | $54,000 |
| Salary growth | 2.0% a year |
| Employee contribution rate | 6.0% of salary |
| Employer match | 50% of the first 6% contributed, an effective 3.0% of salary |
| First year total contribution | $4,860 |

## The lineup (statement inputs) and the fee sources

The participant holds only the three American Funds R-6 funds. The
other three funds are in the same plan lineup with zero balances,
which is what makes an in-plan switch possible.

| Fund | Ticker | Asset class | Expense ratio | Balance | Share of new contributions | Source for the expense ratio |
| --- | --- | --- | --- | --- | --- | --- |
| American Funds The Growth Fund of America Class R-6 | RGAGX | US equity | 0.290% | $28,400 | 50% | Capital Group fund page, net expense ratio as of the fund prospectus filed October 30, 2026; checked December 22, 2026 |
| Fidelity 500 Index Fund | FXAIX | US equity | 0.015% | $0 | 0% | Fidelity summary prospectus dated April 29, 2026, total annual operating expenses 0.015% |
| American Funds EUPAC Fund Class R-6 | RERGX | International equity | 0.470% | $12,600 | 25% | Capital Group fund page, net expense ratio as of the fund prospectus filed May 29, 2026; checked December 22, 2026. The fund was renamed from EuroPacific Growth Fund to EUPAC Fund effective June 1, 2025 |
| Vanguard Total International Stock Index Fund Admiral Shares | VTIAX | International equity | 0.090% | $0 | 0% | Vanguard summary prospectus dated February 27, 2026, total annual fund operating expenses 0.09% |
| American Funds The Bond Fund of America Class R-6 | RBFGX | US bond | 0.230% | $9,000 | 25% | Capital Group fund page, net and gross expense ratio 0.23% as of the fund prospectus; checked December 22, 2026 |
| Vanguard Total Bond Market Index Fund Admiral Shares | VBTLX | US bond | 0.040% | $0 | 0% | Vanguard summary prospectus dated April 28, 2026, total annual fund operating expenses 0.04% |

Total current balance: $50,000. Blended expense ratio of the current
holdings: 0.325% weighted by balance, 0.320% weighted by the
contribution split.

## Assumptions (labeled, not forecasts)

- Gross annual return before fees: 7.0%. An ASSUMPTION entered by the
  user, not a forecast and not a sourced index return. The same return
  path is applied to the current lineup, the benchmark, and the
  switch scenario, so fees are the only difference between them.
- Low cost benchmark expense ratio: 0.050%. An ASSUMPTION standing for
  a low cost index lineup. For scale, the funds in this very lineup
  charge 0.015% to 0.090% on the index side (sources above).
- Contributions are made at the end of each year and grow with salary.
  Each fund earns the gross assumption minus its own expense ratio.
  The model never assumes one fund outperforms another.
- Monte Carlo: 5,000 simulations, seed 20261222, annual gross returns
  drawn from a normal distribution with mean 7.0% and volatility
  15.0%, the same draws for both scenarios. Simplification, stated
  here and in the app: each scenario is one blended account charged
  its balance weighted fee.

## Results on the stated assumptions

| Measure | Value |
| --- | --- |
| Projected balance at 67, current lineup | $818,774 |
| Projected balance at 67, low cost benchmark | $865,655 |
| Lifetime fee drag | $46,881 |
| Fee drag as a share of the benchmark balance | 5.4% |
| Projected balance if switched inside the lineup | $867,609 |
| Recovered by switching | $48,835 |

The switch recovers slightly more than the benchmark drag because
the switched mix (0.015%, 0.090%, and 0.040% funds) blends to about
0.038% on current balances, a little under the 0.050% benchmark
assumption. Both figures are reported as computed; neither is rounded
toward a nicer story.

Monte Carlo distribution of the balance at 67:

| Percentile | Current lineup | Low cost benchmark |
| --- | --- | --- |
| 10th | $334,160 | $351,993 |
| 25th | $455,835 | $479,963 |
| Median | $675,897 | $713,726 |
| 75th | $1,010,113 | $1,069,961 |
| 90th | $1,448,883 | $1,535,188 |

Median drag $37,829. Because both scenarios use the same return
draws, the benchmark finishes ahead in every simulation by
construction; the point of the table is the range of outcomes, not
the win rate.

Sensitivity, projected balance at 67:

| Lever | Scenario | Balance | Change vs base |
| --- | --- | --- | --- |
| Fees | All fees 0.25pp lower | $861,060 | +$42,286 |
| Fees | All fees 0.25pp higher | $778,090 | -$40,684 |
| Contribution rate | 2pp more of salary | $928,323 | +$109,549 |
| Contribution rate | 2pp less of salary | $709,225 | -$109,549 |
| Retirement age | 2 years later | $949,823 | +$131,049 |
| Retirement age | 2 years sooner | $704,239 | -$114,535 |

For this saver the ranking is: time (retirement age) first, then the
contribution rate, then fees. Fees are still the only lever the plan
itself controls through the lineup, which is what the sponsor letter
is about.

One more computed illustration: adding a full percentage point to
every fee in this lineup (the situation at many small plans) cuts the
projected balance to $668,967, a loss of $149,807 or 18.3% of the base
case. The project brief frames one point of fees as roughly a quarter
of a nest egg over a full career; on this sample (age 38, 29 years,
contributions still flowing) the computed figure is 18.3%, and the
computed figure is the one this project reports.

## Deliverables for this case

- Switch plan: docs/switch_plan_sample.md (funds in this lineup only)
- Sponsor letter: docs/sponsor_letter_sample.md
- Workbook: fee_drag_template.xlsx, prefilled with this statement;
  its Analysis sheet reproduces every deterministic figure above as
  live formulas (verified against the Python core by LibreOffice
  recalculation, 82 cells, maximum relative difference 2.9e-15)

## Disclaimer

Education only. This is not personalized financial advice, and it is
not a recommendation to buy, sell, or switch any fund. Every figure
is a simulation built on the stated return and fee assumptions; a
simulation is not a promise of a retirement outcome. Past performance
does not guarantee future results. Read the fund prospectus and the
plan fee disclosures before making any change.
