# Fee Drag

A 401(k) fee and retirement outcome audit that shows, in dollars,
what plan fees cost over a working life.

Workers at small employers often pay plan fees several times higher
than participants in large plans, and one percentage point of fees
across a career can consume a large share of a nest egg. Fee Drag
takes the statement a saver already has, plus four survey answers,
and turns the fee question into plain numbers: what the current
lineup is projected to leave them, what the same saving path leaves
at a low cost benchmark, and the dollar gap between the two.

## What it calculates

- Lifetime fee drag in dollars: the projected balance at retirement
  under the current lineup, against a low cost benchmark run on the
  same contributions and the same return path, so fees are the only
  difference.
- A Monte Carlo distribution of retirement balances (10th to 90th
  percentile), because a range of outcomes is more honest than a
  single point estimate.
- Sensitivity to the three levers the saver can actually move: fees,
  contribution rate, and retirement age, each shown as a dollar change
  from the base case.
- A plain language switch plan that uses only funds already in the
  plan lineup: for each asset class, the cheapest fund in that class
  inside this plan.
- A template letter asking the plan sponsor about fees, in the frame
  of the sponsor fiduciary duty to monitor plan costs.

Every return and fee assumption is an input and is labeled on every
output. The model never assumes one fund will outperform another;
inside the model, funds differ only by fee, which is exactly the
comparison a fee audit should make.

## Files

| File | What it does |
| --- | --- |
| `feedrag.py` | Core calculations: projection, fee drag against the benchmark, switch plan inside the lineup, sensitivity, Monte Carlo, letter and switch plan text. |
| `app.py` | Streamlit app: survey and lineup inputs, fee drag, distribution, sensitivity, switch plan and letter in one view. |
| `build_workbook.py` | Builds `fee_drag_template.xlsx`: Inputs sheet to fill from a statement, Analysis sheet as live Excel formulas implementing the same closed form as the core. |
| `data/sample_statement.json` | The anonymized sample statement (invented participant, real sourced fund fees). |
| `sample_statement.csv` | The same lineup in statement export format, the input shape the core reads. |
| `docs/case_sample_statement.md` | The sample statement, every expense ratio with its source and date, the assumptions, and the results. |
| `docs/switch_plan_sample.md` | The switch plan for the sample, funds in the lineup only. |
| `docs/sponsor_letter_sample.md` | The sponsor letter, filled in for the sample. |
| `tests/test_feedrag.py` | Pytest tests, including the closed form checked against a year by year recursion and the sample case end to end. |

## Case: anonymized sample statement, small employer 401(k)

Saver age 38, retires at 67, salary $54,000, contributing 6 percent
with a 3 percent employer match, $50,000 held across three American
Funds R-6 funds (blended fee 0.325 percent) in a lineup that also
offers three index funds at 0.015 to 0.090 percent. On the stated
assumptions (7 percent gross return, 0.05 percent benchmark fee):

- Projected balance at 67: $818,774 in the current lineup against
  $865,655 at the benchmark, a lifetime fee drag of $46,881, or
  5.4 percent of the benchmark balance.
- Switching inside the lineup, same asset classes, cheapest fund in
  each class, lifts the projection to $867,609 and recovers $48,835.
- Monte Carlo median balance: $675,897 against $713,726 at the
  benchmark, a median drag of $37,829, inside a 10th to 90th
  percentile range of $334,160 to $1,448,883.
- Lever ranking for this saver: retiring 2 years later adds $131,049,
  contributing 2 points more of salary adds $109,549, and cutting
  every fee by a quarter point adds $42,286.

See `docs/case_sample_statement.md` for the full case, sources, and
method notes.

## How to run

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python build_workbook.py
.venv/bin/streamlit run app.py
.venv/bin/python -m pytest tests/ -q
```

## Guardrails and disclaimer

Education only. This is not personalized financial advice, and it is
not a recommendation to buy, sell, or switch any fund. Every figure
is a simulation built on the stated return and fee assumptions; a
simulation is not a promise of a retirement outcome. Past performance
does not guarantee future results. Read the fund prospectus and the
plan fee disclosures before making any change. The disclaimer is
printed on the app, the workbook, the switch plan, and the sponsor
letter, so no output travels without it.
