"""Fee Drag Streamlit app.

Run: streamlit run app.py
One view with the fee drag in dollars, the Monte Carlo distribution,
the sensitivity to fees, contribution rate and retirement age, the
switch plan inside the existing lineup, and the sponsor letter.
Prefilled with the anonymized sample statement; edit any input and
every result moves.
"""
import json
import os

import pandas as pd
import streamlit as st

from feedrag import (DISCLAIMER, blended_fee, fee_drag, monte_carlo,
                     sensitivity, sponsor_letter, switch_plan,
                     switch_plan_text, switch_projection)

HERE = os.path.dirname(os.path.abspath(__file__))
CASE = json.load(open(os.path.join(HERE, "data", "sample_statement.json")))

st.set_page_config(page_title="Fee Drag", layout="wide")
st.title("Fee Drag")
st.caption("A 401(k) fee and retirement outcome audit: what plan fees "
           "cost, in dollars, over a working life.")
st.info(DISCLAIMER)

with st.sidebar:
    st.header("Saver survey")
    p0 = CASE["profile"]
    profile = {
        "age": st.number_input("Age", 18, 99, p0["age"]),
        "retirement_age": st.number_input("Retirement age", 19, 100, p0["retirement_age"]),
        "salary": st.number_input("Current salary ($)", 0, None, p0["salary"]),
        "salary_growth": st.number_input("Salary growth rate", 0.0, 0.2, p0["salary_growth"], step=0.005, format="%.3f"),
        "employee_contribution_rate": st.number_input("Employee contribution rate", 0.0, 1.0, p0["employee_contribution_rate"], step=0.01, format="%.3f"),
        "employer_match_rate": st.number_input("Employer match (effective share of salary)", 0.0, 1.0, p0["employer_match_rate"], step=0.005, format="%.3f"),
    }
    st.header("Assumptions (labeled, not forecasts)")
    a0 = CASE["assumptions"]
    assumptions = dict(a0)
    assumptions["gross_return"] = st.number_input(
        "Gross annual return before fees (ASSUMPTION)", -0.05, 0.2,
        a0["gross_return"], step=0.005, format="%.3f")
    assumptions["benchmark_expense_ratio"] = st.number_input(
        "Low cost benchmark expense ratio (ASSUMPTION)", 0.0, 0.02,
        a0["benchmark_expense_ratio"], step=0.0005, format="%.4f")
    assumptions["mc_return_volatility"] = st.number_input(
        "Monte Carlo return volatility (ASSUMPTION)", 0.0, 0.5,
        a0["mc_return_volatility"], step=0.01, format="%.2f")

st.subheader("Fund lineup (from the plan statement)")
st.caption("Edit fees, balances and the contribution split. Splits must "
           "add to 100 percent. Expense ratios of the sample funds are "
           "real public figures, sourced in docs/case_sample_statement.md.")
edited = st.data_editor(
    pd.DataFrame([{k: f[k] for k in
                   ("name", "ticker", "asset_class", "expense_ratio",
                    "balance", "contribution_split")}
                  for f in CASE["funds"]]),
    use_container_width=True, num_rows="dynamic",
    key="lineup")
funds = edited.to_dict("records")
for f in funds:
    f["expense_ratio"] = float(f["expense_ratio"])
    f["balance"] = float(f["balance"])
    f["contribution_split"] = float(f["contribution_split"])

try:
    drag = fee_drag(funds, profile, assumptions)
    moves = switch_plan(funds)
    sw = switch_projection(funds, profile, assumptions)
    sens = sensitivity(funds, profile, assumptions)
    mc = monte_carlo(funds, profile, assumptions)
except ValueError as e:
    st.error(str(e))
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Projected balance, current lineup", f"${drag['actual_final']:,.0f}")
c2.metric("Same saver at the low cost benchmark", f"${drag['benchmark_final']:,.0f}")
c3.metric("Lifetime fee drag", f"${drag['drag_dollars']:,.0f}",
          f"{drag['drag_share_of_benchmark']:.1%} of the benchmark balance")
c4.metric("Blended fee now", f"{drag['blended_fee_balance_weighted']:.3%}",
          f"benchmark {drag['benchmark_expense_ratio']:.3%}")
st.caption(f"{drag['years']} years to retirement. Same contributions and "
           f"same return path in both columns; fees are the only difference. "
           f"Gross return assumption {assumptions['gross_return']:.1%}.")

st.subheader("Monte Carlo: a range, not a point estimate")
mc_table = pd.DataFrame({
    "Percentile": ["10th", "25th", "Median", "75th", "90th"],
    "Current lineup ($)": [mc["actual_percentiles"][p] for p in (10, 25, 50, 75, 90)],
    "Low cost benchmark ($)": [mc["benchmark_percentiles"][p] for p in (10, 25, 50, 75, 90)],
})
st.dataframe(mc_table, use_container_width=True)
st.bar_chart(mc_table.set_index("Percentile"))
st.caption(f"{mc['n_simulations']:,} simulations, seed {mc['seed']}, annual "
           f"returns drawn from a normal distribution with mean "
           f"{assumptions.get('mc_mean_return', assumptions['gross_return']):.1%} "
           f"and volatility {assumptions['mc_return_volatility']:.0%}, the "
           f"same draws for both scenarios. Median drag "
           f"${mc['median_drag']:,.0f}; the benchmark finishes ahead in "
           f"{mc['share_benchmark_ahead']:.0%} of simulations. Simplification: "
           f"one blended account per scenario at its balance weighted fee.")

st.subheader("Sensitivity: the three levers you can move")
sens_table = pd.DataFrame([{
    "Scenario": label, "Projected balance ($)": value,
    "Change vs base ($)": value - sens["base"],
} for label, value in [
    ("Fees 0.25pp lower", sens["fees_minus_25bp"]),
    ("Fees 0.25pp higher", sens["fees_plus_25bp"]),
    ("Contribute 2pp more of salary", sens["contribution_plus_2pp"]),
    ("Contribute 2pp less of salary", sens["contribution_minus_2pp"]),
    ("Retire 2 years later", sens["retire_plus_2y"]),
    ("Retire 2 years sooner", sens["retire_minus_2y"]),
    ("Base case", sens["base"]),
]])
st.dataframe(sens_table, use_container_width=True)

st.subheader("Switch plan (funds already in this plan only)")
st.text(switch_plan_text(moves, sw, drag))

st.subheader("Template letter to the plan sponsor")
letter = sponsor_letter(profile, drag, moves)
st.text_area("Copy, fill in the plan and sponsor names, and send", letter,
             height=420)
st.download_button("Download the letter as text", letter,
                   file_name="sponsor_fee_letter.txt")
st.caption(DISCLAIMER)
