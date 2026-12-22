import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from feedrag import (DISCLAIMER, analyze, benchmark_projection, blended_fee,
                     cheapest_in_class, fee_drag, load_case, load_lineup_csv,
                     monte_carlo, project_fund, project_plan, sensitivity,
                     sponsor_letter, switch_plan, switch_projection,
                     validate_lineup)

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASE = load_case(os.path.join(HERE, "data", "sample_statement.json"))
FUNDS, PROFILE, ASSUMP = CASE["funds"], CASE["profile"], CASE["assumptions"]


def brute_force_fund(balance, split, c1, years, gross, fee, growth):
    """Year by year recursion, the definition the closed form must match."""
    net = gross - fee
    bal, contrib = balance, c1 * split
    for _ in range(years):
        bal = bal * (1.0 + net) + contrib
        contrib *= (1.0 + growth)
    return bal


def test_closed_form_matches_recursion():
    got = project_fund(28400, 0.5, 4860, 29, 0.07, 0.0029, 0.02)
    want = brute_force_fund(28400, 0.5, 4860, 29, 0.07, 0.0029, 0.02)
    assert abs(got - want) < 1e-6 * want


def test_annuity_edge_when_net_equals_growth():
    # fee chosen so net return equals salary growth exactly.
    got = project_fund(1000, 1.0, 100, 10, 0.07, 0.05, 0.02)
    want = brute_force_fund(1000, 1.0, 100, 10, 0.07, 0.05, 0.02)
    assert abs(got - want) < 1e-6 * want


def test_zero_years_returns_balance():
    assert project_fund(5000, 0.5, 4860, 0, 0.07, 0.003, 0.02) == 5000


def test_drag_zero_when_lineup_fee_equals_benchmark():
    funds = [{"name": "Only Fund", "ticker": "ONE", "asset_class": "US equity",
              "expense_ratio": ASSUMP["benchmark_expense_ratio"],
              "balance": 10000, "contribution_split": 1.0}]
    drag = fee_drag(funds, PROFILE, ASSUMP)
    assert abs(drag["drag_dollars"]) < 1e-6


def test_sample_blended_fees_hand_checked():
    # (28400*0.0029 + 12600*0.0047 + 9000*0.0023) / 50000
    assert abs(blended_fee(FUNDS, "balance") - 162.28 / 50000) < 1e-12
    # 0.5*0.0029 + 0.25*0.0047 + 0.25*0.0023
    assert abs(blended_fee(FUNDS, "contribution") - 0.0032) < 1e-12


def test_sample_drag_positive_and_sane_share():
    drag = fee_drag(FUNDS, PROFILE, ASSUMP)
    assert drag["drag_dollars"] > 0
    assert 0 < drag["drag_share_of_benchmark"] < 0.25
    assert drag["benchmark_final"] > drag["actual_final"]


def test_switch_targets_are_cheapest_in_class_and_in_lineup():
    best = cheapest_in_class(FUNDS)
    assert best["US equity"]["ticker"] == "FXAIX"
    assert best["International equity"]["ticker"] == "VTIAX"
    assert best["US bond"]["ticker"] == "VBTLX"
    names = {f["name"] for f in FUNDS}
    for m in switch_plan(FUNDS):
        assert m["to"] in names
        assert m["to_fee"] <= m["from_fee"]


def test_switch_moves_for_sample():
    moves = {m["from_ticker"]: m for m in switch_plan(FUNDS)}
    assert moves["RGAGX"]["to_ticker"] == "FXAIX"
    assert moves["RERGX"]["to_ticker"] == "VTIAX"
    assert moves["RBFGX"]["to_ticker"] == "VBTLX"
    # Funds with no balance and no contributions are targets only.
    assert "FXAIX" not in moves


def test_switch_recovers_money_on_sample():
    sw = switch_projection(FUNDS, PROFILE, ASSUMP)
    actual = project_plan(FUNDS, PROFILE, ASSUMP)["total"]
    assert sw["total"] > actual
    assert abs(sw["recovered_dollars"] - (sw["total"] - actual)) < 1e-6


def test_switch_noop_when_already_cheapest():
    funds = [{"name": "Cheap", "ticker": "CHP", "asset_class": "US equity",
              "expense_ratio": 0.0002, "balance": 5000,
              "contribution_split": 1.0}]
    moves = switch_plan(funds)
    assert moves[0]["action"] == "keep"
    assert abs(switch_projection(funds, PROFILE, ASSUMP)["recovered_dollars"]) < 1e-6


def test_sensitivity_ordering():
    s = sensitivity(FUNDS, PROFILE, ASSUMP)
    assert s["fees_minus_25bp"] > s["base"] > s["fees_plus_25bp"]
    assert s["contribution_plus_2pp"] > s["base"] > s["contribution_minus_2pp"]
    assert s["retire_plus_2y"] > s["base"] > s["retire_minus_2y"]


def test_monte_carlo_reproducible_and_ordered():
    mc1 = monte_carlo(FUNDS, PROFILE, ASSUMP, n_sims=500, seed=7)
    mc2 = monte_carlo(FUNDS, PROFILE, ASSUMP, n_sims=500, seed=7)
    assert mc1 == mc2
    a = mc1["actual_percentiles"]
    assert a[10] < a[50] < a[90]
    assert mc1["benchmark_percentiles"][50] > a[50]
    assert mc1["median_drag"] > 0
    assert mc1["share_benchmark_ahead"] > 0.9


def test_monte_carlo_median_in_deterministic_ballpark():
    mc = monte_carlo(FUNDS, PROFILE, ASSUMP, n_sims=2000, seed=3)
    det = project_plan(FUNDS, PROFILE, ASSUMP)["total"]
    assert abs(mc["actual_percentiles"][50] - det) / det < 0.20


def test_validate_lineup_rejects_bad_inputs():
    bad = [dict(FUNDS[0]), dict(FUNDS[1])]
    bad[0]["contribution_split"] = 0.4
    bad[1]["contribution_split"] = 0.4
    try:
        validate_lineup(bad)
        raise AssertionError("splits summing to 0.8 were accepted")
    except ValueError:
        pass
    bad2 = [dict(FUNDS[0], expense_ratio=-0.01, contribution_split=1.0)]
    try:
        validate_lineup(bad2)
        raise AssertionError("negative fee was accepted")
    except ValueError:
        pass


def test_lineup_csv_matches_sample_json():
    csv_funds = load_lineup_csv(os.path.join(HERE, "sample_statement.csv"))
    assert len(csv_funds) == len(FUNDS)
    for a, b in zip(csv_funds, FUNDS):
        assert a["ticker"] == b["ticker"]
        assert a["expense_ratio"] == b["expense_ratio"]
        assert a["balance"] == b["balance"]
        assert a["contribution_split"] == b["contribution_split"]


def test_analyze_end_to_end_and_texts_carry_disclaimer():
    out = analyze(CASE)
    assert out["drag"]["drag_dollars"] > 0
    assert DISCLAIMER in out["switch_plan_text"]
    letter = sponsor_letter(PROFILE, out["drag"], out["moves"])
    assert DISCLAIMER in letter
    assert f"${out['drag']['drag_dollars']:,.0f}" in letter
    assert "fiduciaries have a duty to monitor" in letter


def test_workbook_builds_with_live_formulas(tmp_path):
    import build_workbook
    from openpyxl import load_workbook
    out = str(tmp_path / "wb.xlsx")
    build_workbook.build(out)
    wb = load_workbook(out)
    assert wb.sheetnames == ["README", "Inputs", "Analysis"]
    ws = wb["Analysis"]
    assert str(ws["G2"].value).startswith("=")
    assert "_xlfn.MINIFS" in str(ws["F2"].value)
    inputs = wb["Inputs"]
    assert inputs["B4"].value == PROFILE["age"]
    assert inputs["B10"].value == "=B5-B4"
    readme = wb["README"]["A8"].value
    assert "not personalized financial advice" in readme
