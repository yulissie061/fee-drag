"""Fee Drag core calculations.

A 401(k) fee and retirement outcome audit. Given a saver's profile
(age, salary, contribution rate, employer match), a fund lineup taken
from a plan statement (fund names, expense ratios, balances, and the
contribution split across funds), and a stated gross return assumption,
this module calculates:

- the projected balance at retirement under the current lineup,
- the lifetime fee drag in dollars, measured against a low cost
  benchmark run on the SAME contributions and the SAME return path, so
  the only difference between the two paths is fees,
- a Monte Carlo distribution of retirement balances, because a range
  of outcomes is more honest than a single point estimate,
- sensitivity to the three levers the saver can actually move: fees,
  contribution rate, and retirement age,
- a switch plan that uses only funds already in the lineup: for each
  asset class, the cheapest fund in that class inside this plan.

Conventions, stated once and used everywhere (the XLSX template uses
the same formulas):
- Contributions are made at the end of each year. Salary grows at the
  stated salary growth rate, so the contribution in year t is
  salary * (1 + growth) ** (t - 1) * (employee rate + employer match
  rate), with the employer match stated as an effective share of
  salary.
- Each fund earns the same gross return assumption minus its own
  expense ratio. The model does not pretend one fund will outperform
  another; fee differences are the whole comparison.
- A fund projection has the closed form
    balance * (1 + r) ** n + split * C1 * A(r, g, n)
  where r is the net return, C1 the first year total contribution, g
  the salary growth rate, n the years to retirement, and the growing
  annuity factor A is ((1 + r) ** n - (1 + g) ** n) / (r - g), or
  n * (1 + r) ** (n - 1) when r is within 1e-10 of g (the limit form;
  near equality the direct formula loses all precision to
  cancellation, in Excel exactly as in Python).
- Monte Carlo uses one blended account per scenario (the current
  lineup at its balance weighted average fee, and the benchmark at the
  benchmark fee), the same random return draws for both scenarios, and
  annual returns drawn from a normal distribution with the stated mean
  and volatility. That simplification is stated on every output.
"""

import csv
import json

import numpy as np

DISCLAIMER = ("Education only. This is not personalized financial advice, "
              "and it is not a recommendation to buy, sell, or switch any "
              "fund. Every figure is a simulation built on the stated "
              "return and fee assumptions; a simulation is not a promise "
              "of a retirement outcome. Past performance does not "
              "guarantee future results. Read the fund prospectus and "
              "the plan fee disclosures before making any change.")


def load_case(path):
    with open(path) as f:
        return json.load(f)


def load_lineup_csv(path):
    """Load a fund lineup export: fund_name, ticker, asset_class,
    expense_ratio, balance, contribution_split."""
    funds = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            funds.append({
                "name": row["fund_name"],
                "ticker": row["ticker"],
                "asset_class": row["asset_class"],
                "expense_ratio": float(row["expense_ratio"]),
                "balance": float(row["balance"]),
                "contribution_split": float(row["contribution_split"]),
            })
    return funds


def validate_lineup(funds):
    """Raise ValueError on a lineup that cannot be audited."""
    if not funds:
        raise ValueError("lineup is empty")
    names = [f["name"] for f in funds]
    if len(set(names)) != len(names):
        raise ValueError("fund names must be unique")
    total_split = 0.0
    for f in funds:
        if not (0.0 <= f["expense_ratio"] <= 0.05):
            raise ValueError(f"expense ratio out of range for {f['name']}")
        if f["balance"] < 0:
            raise ValueError(f"negative balance for {f['name']}")
        if f["contribution_split"] < 0:
            raise ValueError(f"negative contribution split for {f['name']}")
        total_split += f["contribution_split"]
    if abs(total_split - 1.0) > 1e-6:
        raise ValueError(f"contribution splits sum to {total_split}, not 1")
    return True


def validate_profile(profile):
    if not (0 < profile["age"] < profile["retirement_age"] <= 100):
        raise ValueError("need 0 < age < retirement age <= 100")
    if profile["salary"] <= 0:
        raise ValueError("salary must be positive")
    for key in ("employee_contribution_rate", "employer_match_rate"):
        if not (0.0 <= profile[key] <= 1.0):
            raise ValueError(f"{key} out of range")
    return True


def years_to_retirement(profile, retirement_age_delta=0):
    return profile["retirement_age"] + retirement_age_delta - profile["age"]


def first_year_contribution(profile, employee_rate_delta=0.0):
    emp = max(0.0, profile["employee_contribution_rate"] + employee_rate_delta)
    return profile["salary"] * (emp + profile["employer_match_rate"])


def _annuity_factor(net_return, growth, years):
    """Future value at year `years` of a contribution stream that
    starts at 1 in year 1 and grows at `growth`, with each payment
    made at year end and compounding at `net_return` afterwards."""
    if years <= 0:
        return 0.0
    if abs(net_return - growth) < 1e-10:
        return years * (1.0 + net_return) ** (years - 1)
    return ((1.0 + net_return) ** years - (1.0 + growth) ** years) / (net_return - growth)


def project_fund(balance, split, first_year_contrib, years, gross_return,
                 fee, salary_growth):
    """Projected value of one fund at retirement (closed form)."""
    net = gross_return - fee
    return (balance * (1.0 + net) ** years
            + split * first_year_contrib * _annuity_factor(net, salary_growth, years))


def project_plan(funds, profile, assumptions, fee_shift=0.0,
                 employee_rate_delta=0.0, retirement_age_delta=0):
    """Projected balance per fund and in total, under optional lever
    shifts. Fees are floored at zero after a negative shift."""
    validate_lineup(funds)
    validate_profile(profile)
    years = years_to_retirement(profile, retirement_age_delta)
    c1 = first_year_contribution(profile, employee_rate_delta)
    gross = assumptions["gross_return"]
    g = profile["salary_growth"]
    per_fund = {}
    for f in funds:
        fee = max(0.0, f["expense_ratio"] + fee_shift)
        per_fund[f["name"]] = project_fund(
            f["balance"], f["contribution_split"], c1, years, gross, fee, g)
    return {"years": years, "first_year_contribution": c1,
            "per_fund": per_fund, "total": sum(per_fund.values())}


def benchmark_projection(funds, profile, assumptions, **shifts):
    """The same saver, same contributions, same return path, with every
    dollar charged the low cost benchmark expense ratio instead."""
    total_balance = sum(f["balance"] for f in funds)
    years = years_to_retirement(profile, shifts.get("retirement_age_delta", 0))
    c1 = first_year_contribution(profile, shifts.get("employee_rate_delta", 0.0))
    return project_fund(total_balance, 1.0, c1, years,
                         assumptions["gross_return"],
                         assumptions["benchmark_expense_ratio"],
                         profile["salary_growth"])


def blended_fee(funds, by="balance"):
    """Weighted average expense ratio of the lineup. Weights are the
    current balances, or the contribution split when by='contribution'.
    A zero total weight returns None rather than a silent zero."""
    if by == "balance":
        weights = [f["balance"] for f in funds]
    else:
        weights = [f["contribution_split"] for f in funds]
    total = sum(weights)
    if total == 0:
        return None
    return sum(f["expense_ratio"] * w for f, w in zip(funds, weights)) / total


def fee_drag(funds, profile, assumptions):
    """Lifetime fee drag in dollars against the low cost benchmark."""
    actual = project_plan(funds, profile, assumptions)
    bench = benchmark_projection(funds, profile, assumptions)
    return {
        "actual_final": actual["total"],
        "benchmark_final": bench,
        "drag_dollars": bench - actual["total"],
        "drag_share_of_benchmark": (bench - actual["total"]) / bench if bench else None,
        "blended_fee_balance_weighted": blended_fee(funds, "balance"),
        "blended_fee_contribution_weighted": blended_fee(funds, "contribution"),
        "benchmark_expense_ratio": assumptions["benchmark_expense_ratio"],
        "years": actual["years"],
    }


def cheapest_in_class(funds):
    """Map each asset class to the cheapest fund in that class within
    this lineup. Ties go to the fund listed first."""
    best = {}
    for f in funds:
        cur = best.get(f["asset_class"])
        if cur is None or f["expense_ratio"] < cur["expense_ratio"]:
            best[f["asset_class"]] = f
    return best


def switch_plan(funds):
    """Plain language switch plan using only funds in this lineup.

    One entry per fund that holds money or receives contributions:
    keep it if it is already the cheapest in its asset class, else
    switch the balance and the future contributions to the cheapest
    fund in the same class. Funds with no balance and no contributions
    appear only as switch targets, never as sources.
    """
    validate_lineup(funds)
    best = cheapest_in_class(funds)
    moves = []
    for f in funds:
        if f["balance"] == 0 and f["contribution_split"] == 0:
            continue
        target = best[f["asset_class"]]
        moves.append({
            "from": f["name"],
            "from_ticker": f["ticker"],
            "asset_class": f["asset_class"],
            "from_fee": f["expense_ratio"],
            "to": target["name"],
            "to_ticker": target["ticker"],
            "to_fee": target["expense_ratio"],
            "fee_saving": f["expense_ratio"] - target["expense_ratio"],
            "balance": f["balance"],
            "contribution_split": f["contribution_split"],
            "action": "keep" if target["name"] == f["name"] else "switch",
        })
    return moves


def switch_projection(funds, profile, assumptions):
    """Projected balance if every dollar sat in the cheapest fund of
    its own asset class, still inside this lineup. Each source fund is
    projected at its switch target fee, which sums to the same total
    as projecting the merged target funds."""
    best = cheapest_in_class(funds)
    years = years_to_retirement(profile)
    c1 = first_year_contribution(profile)
    gross = assumptions["gross_return"]
    g = profile["salary_growth"]
    per_fund = {}
    for f in funds:
        target_fee = best[f["asset_class"]]["expense_ratio"]
        per_fund[f["name"]] = project_fund(
            f["balance"], f["contribution_split"], c1, years, gross,
            target_fee, g)
    switched_total = sum(per_fund.values())
    actual_total = project_plan(funds, profile, assumptions)["total"]
    return {"per_fund": per_fund, "total": switched_total,
            "recovered_dollars": switched_total - actual_total}


def sensitivity(funds, profile, assumptions):
    """Projected total balance under each lever the saver can move.
    Keys match the sensitivity columns of the XLSX template."""
    return {
        "base": project_plan(funds, profile, assumptions)["total"],
        "fees_minus_25bp": project_plan(funds, profile, assumptions, fee_shift=-0.0025)["total"],
        "fees_plus_25bp": project_plan(funds, profile, assumptions, fee_shift=0.0025)["total"],
        "contribution_plus_2pp": project_plan(funds, profile, assumptions, employee_rate_delta=0.02)["total"],
        "contribution_minus_2pp": project_plan(funds, profile, assumptions, employee_rate_delta=-0.02)["total"],
        "retire_plus_2y": project_plan(funds, profile, assumptions, retirement_age_delta=2)["total"],
        "retire_minus_2y": project_plan(funds, profile, assumptions, retirement_age_delta=-2)["total"],
    }


def monte_carlo(funds, profile, assumptions, n_sims=None, seed=None):
    """Distribution of retirement balances for the current lineup and
    for the benchmark, on the same random return draws.

    Simplification, stated on the output: each scenario is one blended
    account charged a single fee (the balance weighted average fee of
    the lineup, or the benchmark fee), and annual gross returns are
    independent draws from a normal distribution with the stated mean
    and volatility. Contributions follow the same salary path as the
    deterministic model and are made at year end.
    """
    n_sims = n_sims or assumptions.get("mc_simulations", 5000)
    seed = assumptions.get("mc_seed", 20261222) if seed is None else seed
    rng = np.random.default_rng(seed)
    years = years_to_retirement(profile)
    mean = assumptions.get("mc_mean_return", assumptions["gross_return"])
    vol = assumptions.get("mc_return_volatility", 0.15)
    draws = np.clip(rng.normal(mean, vol, size=(n_sims, years)), -0.95, None)
    salary = profile["salary"]
    rate = profile["employee_contribution_rate"] + profile["employer_match_rate"]
    start = sum(f["balance"] for f in funds)
    fee_now = blended_fee(funds, "balance")
    fee_bench = assumptions["benchmark_expense_ratio"]

    def run(fee):
        bal = np.full(n_sims, float(start))
        sal = float(salary)
        for t in range(years):
            bal = bal * (1.0 + draws[:, t] - fee) + sal * rate
            sal *= (1.0 + profile["salary_growth"])
        return bal

    actual = run(fee_now)
    bench = run(fee_bench)
    pcts = (10, 25, 50, 75, 90)
    return {
        "n_simulations": int(n_sims),
        "seed": int(seed),
        "blended_fee_used": fee_now,
        "actual_percentiles": {p: float(np.percentile(actual, p)) for p in pcts},
        "benchmark_percentiles": {p: float(np.percentile(bench, p)) for p in pcts},
        "median_drag": float(np.median(bench) - np.median(actual)),
        "share_benchmark_ahead": float(np.mean(bench > actual)),
    }


def switch_plan_text(moves, switch_result, drag):
    """Plain language switch plan, ready to print. Lineup funds only."""
    lines = ["Switch plan (funds already in this plan only)", ""]
    for m in moves:
        if m["action"] == "keep":
            lines.append(
                f"- Keep {m['from']} ({m['from_ticker']}, {m['asset_class']}): "
                f"at {m['from_fee']:.3%} it is already the cheapest "
                f"{m['asset_class']} fund in this lineup.")
        else:
            lines.append(
                f"- Switch {m['from']} ({m['from_ticker']}, {m['asset_class']}, "
                f"fee {m['from_fee']:.3%}) to {m['to']} ({m['to_ticker']}, "
                f"fee {m['to_fee']:.3%}): move the ${m['balance']:,.0f} balance "
                f"and the {m['contribution_split']:.0%} share of new "
                f"contributions. Same asset class, "
                f"{m['fee_saving']:.3%} a year less in fees.")
    lines.append("")
    lines.append(
        f"Projected effect on the stated assumptions: the balance at "
        f"retirement rises by ${switch_result['recovered_dollars']:,.0f}, "
        f"from ${drag['actual_final']:,.0f} to ${switch_result['total']:,.0f}. "
        f"That is a simulation, not a promise. A switch changes fees only "
        f"inside this model; the two funds are not identical investments, "
        f"and their returns will differ in real life.")
    lines.append("")
    lines.append(DISCLAIMER)
    return "\n".join(lines)


def sponsor_letter(profile, drag, moves, plan_name="the plan",
                   sponsor_name="Plan Sponsor", date_text=""):
    """Template letter asking the plan sponsor about fees, in the
    frame of the sponsor fiduciary duty to monitor plan costs.
    Placeholders stay visible where the saver must fill in facts."""
    high = [m for m in moves if m["action"] == "switch"]
    lines = []
    if date_text:
        lines.append(date_text)
        lines.append("")
    lines += [
        f"Dear {sponsor_name},",
        "",
        f"I am a participant in {plan_name}. I am writing to ask about "
        f"the investment fees in our plan, which I understand the plan "
        f"fiduciaries have a duty to monitor for reasonableness.",
        "",
        f"Using my own statement and the plan published expense ratios, "
        f"I estimate my current funds charge a blended "
        f"{drag['blended_fee_balance_weighted']:.3%} a year, against "
        f"{drag['benchmark_expense_ratio']:.3%} for a low cost index "
        f"lineup. On the stated assumptions in the attached audit "
        f"(same contributions, same return path, fees the only "
        f"difference), that gap compounds to about "
        f"${drag['drag_dollars']:,.0f} less at retirement over "
        f"{drag['years']} years. I am not asking the plan to predict "
        f"returns; fees are the one part of the outcome the plan "
        f"controls when it chooses the lineup.",
        "",
        "Could you please share:",
        "1. The plan most recent fee disclosure (the 404a-5 participant "
        "fee disclosure) and any benchmarking study of the plan "
        "investment fees.",
        "2. Whether lower cost share classes or index options in the "
        "same asset classes have been considered for the lineup.",
    ]
    if high:
        lines.append(
            "3. Why the plan offers "
            + "; ".join(f"{m['from']} at {m['from_fee']:.3%} when "
                        f"{m['to']} is already in the lineup at "
                        f"{m['to_fee']:.3%}" for m in high)
            + ".")
    lines += [
        "",
        "Thank you for the work of running the plan, and for any "
        "documents you can share. I am asking as a participant who "
        "wants to understand the costs, not as a complaint.",
        "",
        "Sincerely,",
        "A plan participant",
        "",
        DISCLAIMER,
    ]
    return "\n".join(lines)


def analyze(case):
    """Full audit of one case dict: drag, switch, sensitivity, Monte
    Carlo. Used by the app, the docs, and the tests."""
    funds, profile, assumptions = case["funds"], case["profile"], case["assumptions"]
    validate_lineup(funds)
    validate_profile(profile)
    drag = fee_drag(funds, profile, assumptions)
    moves = switch_plan(funds)
    sw = switch_projection(funds, profile, assumptions)
    return {
        "drag": drag,
        "moves": moves,
        "switch": sw,
        "sensitivity": sensitivity(funds, profile, assumptions),
        "monte_carlo": monte_carlo(funds, profile, assumptions),
        "per_fund_final": project_plan(funds, profile, assumptions)["per_fund"],
        "switch_plan_text": switch_plan_text(moves, sw, drag),
    }
