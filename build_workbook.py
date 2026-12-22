"""Build the XLSX statement and survey template for Fee Drag.

Sheets:
  README    how to fill the template, plus the compliance disclaimer
  Inputs    yellow cells are user inputs: the saver survey, the stated
            assumptions, and the fund lineup from the plan statement,
            prefilled with the anonymized sample statement
  Analysis  every result as live Excel formulas: projected balance per
            fund, the switch to the cheapest fund in each asset class,
            the three sensitivity levers, and the summary block with
            the lifetime fee drag against the low cost benchmark

The formulas implement exactly the closed form in feedrag.py
(end of year contributions, salary growth, per fund net return equal
to the gross assumption minus the fund expense ratio), so a
LibreOffice recalculation of this workbook matches the Python core.

Run: python build_workbook.py [output_path]
Requires openpyxl.
"""
import json
import os
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
CASE = json.load(open(os.path.join(HERE, "data", "sample_statement.json")))
from feedrag import DISCLAIMER  # noqa: E402

YELLOW = PatternFill("solid", fgColor="FFFDE7A8")
BOLD = Font(bold=True)
WRAP = Alignment(wrap_text=True, vertical="top")
MONEY = '#,##0'
PCT1 = '0.00%'
PCT3 = '0.000%'

PROFILE_ROWS = [
    ("age", "Age (years)", '0'),
    ("retirement_age", "Retirement age (years)", '0'),
    ("salary", "Current salary ($)", MONEY),
    ("salary_growth", "Salary growth rate", PCT1),
    ("employee_contribution_rate", "Employee contribution rate (share of salary)", PCT1),
    ("employer_match_rate", "Employer match (effective share of salary)", PCT1),
]
# Inputs layout: profile values on rows 4..9, years on row 10,
# assumptions on rows 12..13, first year contribution on row 14,
# fund header on row 17, funds on rows 18..23.
YRS = "Inputs!$B$10"
C1 = "Inputs!$B$14"
GROW = "Inputs!$B$7"
GROSS = "Inputs!$B$12"
BENCH = "Inputs!$B$13"
SAL = "Inputs!$B$6"
EMP = "Inputs!$B$8"
MATCH = "Inputs!$B$9"


def annuity(net, years):
    return (f"IF(ABS({net}-{GROW})<0.0000000001,{years}*(1+{net})^({years}-1),"
            f"((1+{net})^{years}-(1+{GROW})^{years})/({net}-{GROW}))")


def final(balance, split, net, years, c1):
    return (f"{balance}*(1+{net})^{years}"
            f"+{split}*{c1}*{annuity(net, years)}")


def build(path):
    wb = Workbook()
    ws = wb.active
    ws.title = "README"
    ws["A1"] = "Fee Drag, 401(k) statement and survey template"
    ws["A1"].font = Font(bold=True, size=14)
    lines = [
        "Fill only the yellow cells on Inputs: the saver survey, the two stated assumptions, and the fund lineup copied from the plan statement or lineup export (fund name, asset class, expense ratio, balance, and the share of new contributions going to each fund; the shares must add to 100 percent).",
        "Analysis is all formulas. Do not type over it. The same contributions and the same return path run through the current lineup, the low cost benchmark, and the switch scenario, so fees are the only difference between them.",
        "The gross return and the benchmark expense ratio are ASSUMPTIONS, labeled as such on Inputs. They are not forecasts. A simulation is not a promise of a retirement outcome.",
        "The switch columns only ever use funds already in the lineup: for each asset class, the cheapest fund in that class in this plan.",
        "Prefilled with the anonymized sample statement in data/sample_statement.json. The participant is invented; the fund expense ratios are real public figures, sourced in docs/case_sample_statement.md.",
        DISCLAIMER,
    ]
    for i, line in enumerate(lines, start=3):
        ws.cell(row=i, column=1, value=line).alignment = WRAP
    ws.column_dimensions["A"].width = 115

    profile = CASE["profile"]
    assumptions = CASE["assumptions"]
    ws = wb.create_sheet("Inputs")
    ws["A1"] = "Fee Drag inputs"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A3"] = "Saver profile (from the short survey)"
    ws["A3"].font = BOLD
    for i, (key, label, fmt) in enumerate(PROFILE_ROWS):
        r = 4 + i
        ws.cell(row=r, column=1, value=label)
        cell = ws.cell(row=r, column=2, value=profile[key])
        cell.fill = YELLOW
        cell.number_format = fmt
    ws.cell(row=10, column=1, value="Years to retirement (calculated)")
    ws.cell(row=10, column=2, value="=B5-B4").number_format = '0'
    ws["A11"] = "Assumptions (labeled; every result moves with them)"
    ws["A11"].font = BOLD
    ws.cell(row=12, column=1, value="Gross annual return before fees (ASSUMPTION)")
    c = ws.cell(row=12, column=2, value=assumptions["gross_return"])
    c.fill = YELLOW
    c.number_format = PCT1
    ws.cell(row=13, column=1, value="Low cost benchmark expense ratio (ASSUMPTION)")
    c = ws.cell(row=13, column=2, value=assumptions["benchmark_expense_ratio"])
    c.fill = YELLOW
    c.number_format = PCT3
    ws.cell(row=14, column=1, value="First year total contribution (calculated)")
    ws.cell(row=14, column=2, value="=B6*(B8+B9)").number_format = MONEY
    ws.cell(row=14, column=3, value="Salary times (employee rate plus employer match rate)")
    ws["A16"] = "Fund lineup (from the plan statement or lineup export)"
    ws["A16"].font = BOLD
    headers = ["Fund", "Ticker", "Asset class", "Expense ratio",
               "Balance ($)", "Contribution split", "Source"]
    for j, h in enumerate(headers, start=1):
        ws.cell(row=17, column=j, value=h).font = BOLD
    src = "Fund prospectus expense ratio, see docs/case_sample_statement.md"
    for i, f in enumerate(CASE["funds"]):
        r = 18 + i
        vals = [f["name"], f["ticker"], f["asset_class"], f["expense_ratio"],
                f["balance"], f["contribution_split"], src]
        for j, v in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=j, value=v)
            if j <= 6:
                cell.fill = YELLOW
        ws.cell(row=r, column=4).number_format = PCT3
        ws.cell(row=r, column=5).number_format = MONEY
        ws.cell(row=r, column=6).number_format = PCT1
    ws.column_dimensions["A"].width = 58
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 22
    ws.column_dimensions["D"].width = 16
    ws.column_dimensions["E"].width = 16
    ws.column_dimensions["F"].width = 18
    ws.column_dimensions["G"].width = 55

    ws = wb.create_sheet("Analysis")
    headers = ["Fund", "Asset class", "Expense ratio", "Balance ($)",
               "Contribution split", "Lowest fee in this asset class",
               "Final balance, current fund ($)",
               "Final balance, switched to cheapest in class ($)",
               "Final, all fees 0.25pp lower ($)",
               "Final, all fees 0.25pp higher ($)",
               "Final, contribute 2pp more ($)",
               "Final, contribute 2pp less ($)",
               "Final, retire 2 years later ($)",
               "Final, retire 2 years sooner ($)"]
    for j, h in enumerate(headers, start=1):
        ws.cell(row=1, column=j, value=h).font = BOLD
    nfunds = len(CASE["funds"])
    for i in range(nfunds):
        r = 2 + i
        ir = 18 + i
        ws.cell(row=r, column=1, value=f"=Inputs!A{ir}")
        ws.cell(row=r, column=2, value=f"=Inputs!C{ir}")
        ws.cell(row=r, column=3, value=f"=Inputs!D{ir}").number_format = PCT3
        ws.cell(row=r, column=4, value=f"=Inputs!E{ir}").number_format = MONEY
        ws.cell(row=r, column=5, value=f"=Inputs!F{ir}").number_format = PCT1
        # MINIFS is a post-2007 Excel function, so in the XLSX file it
        # must carry the _xlfn. prefix or LibreOffice shows #NAME?.
        ws.cell(row=r, column=6,
                value=f"=_xlfn.MINIFS($C$2:$C${1 + nfunds},$B$2:$B${1 + nfunds},$B{r})").number_format = PCT3
        own = f"({GROSS}-C{r})"
        switched = f"({GROSS}-F{r})"
        low = f"({GROSS}-MAX(0,C{r}-0.0025))"
        high = f"({GROSS}-(C{r}+0.0025))"
        c1_up = f"({SAL}*({EMP}+0.02+{MATCH}))"
        c1_dn = f"({SAL}*(MAX(0,{EMP}-0.02)+{MATCH}))"
        ws.cell(row=r, column=7, value="=" + final(f"D{r}", f"E{r}", own, YRS, C1)).number_format = MONEY
        ws.cell(row=r, column=8, value="=" + final(f"D{r}", f"E{r}", switched, YRS, C1)).number_format = MONEY
        ws.cell(row=r, column=9, value="=" + final(f"D{r}", f"E{r}", low, YRS, C1)).number_format = MONEY
        ws.cell(row=r, column=10, value="=" + final(f"D{r}", f"E{r}", high, YRS, C1)).number_format = MONEY
        ws.cell(row=r, column=11, value="=" + final(f"D{r}", f"E{r}", own, YRS, c1_up)).number_format = MONEY
        ws.cell(row=r, column=12, value="=" + final(f"D{r}", f"E{r}", own, YRS, c1_dn)).number_format = MONEY
        ws.cell(row=r, column=13, value="=" + final(f"D{r}", f"E{r}", own, f"({YRS}+2)", C1)).number_format = MONEY
        ws.cell(row=r, column=14, value="=" + final(f"D{r}", f"E{r}", own, f"({YRS}-2)", C1)).number_format = MONEY
    tr = 2 + nfunds
    ws.cell(row=tr, column=1, value="Total").font = BOLD
    for col in (4, 5, 7, 8, 9, 10, 11, 12, 13, 14):
        letter = get_column_letter(col)
        cell = ws.cell(row=tr, column=col,
                       value=f"=SUM({letter}2:{letter}{tr - 1})")
        cell.font = BOLD
        cell.number_format = PCT1 if col == 5 else MONEY

    sr = tr + 2
    ws.cell(row=sr, column=1, value="Summary (all formulas)").font = BOLD
    bench_net = f"({GROSS}-{BENCH})"
    bench_final = ("=" + f"$D${tr}*(1+{bench_net})^{YRS}"
                   f"+{C1}*{annuity(bench_net, YRS)}")
    summary = [
        ("Projected balance at retirement, current lineup ($)", f"=G{tr}", MONEY),
        ("Projected balance, low cost benchmark ($)", bench_final, MONEY),
        ("Lifetime fee drag ($)", None, MONEY),
        ("Fee drag as share of the benchmark balance", None, PCT1),
        ("Projected balance if switched within the lineup ($)", f"=H{tr}", MONEY),
        ("Recovered by switching within the lineup ($)", None, MONEY),
        ("Blended expense ratio, balance weighted",
         f"=SUMPRODUCT($C$2:$C${tr - 1},$D$2:$D${tr - 1})/$D${tr}", PCT3),
        ("Blended expense ratio, contribution weighted",
         f"=SUMPRODUCT($C$2:$C${tr - 1},$E$2:$E${tr - 1})/$E${tr}", PCT3),
        ("If every fee were 0.25pp lower ($)", f"=I{tr}", MONEY),
        ("If every fee were 0.25pp higher ($)", f"=J{tr}", MONEY),
        ("If the employee contributed 2pp more of salary ($)", f"=K{tr}", MONEY),
        ("If the employee contributed 2pp less of salary ($)", f"=L{tr}", MONEY),
        ("If retirement were 2 years later ($)", f"=M{tr}", MONEY),
        ("If retirement were 2 years sooner ($)", f"=N{tr}", MONEY),
    ]
    row_of = {}
    for i, (label, formula, fmt) in enumerate(summary):
        r = sr + 1 + i
        row_of[label] = r
        ws.cell(row=r, column=1, value=label)
        if formula is not None:
            ws.cell(row=r, column=2, value=formula).number_format = fmt
    cur = row_of["Projected balance at retirement, current lineup ($)"]
    ben = row_of["Projected balance, low cost benchmark ($)"]
    drg = row_of["Lifetime fee drag ($)"]
    shr = row_of["Fee drag as share of the benchmark balance"]
    swt = row_of["Projected balance if switched within the lineup ($)"]
    rec = row_of["Recovered by switching within the lineup ($)"]
    ws.cell(row=drg, column=2, value=f"=B{ben}-B{cur}").number_format = MONEY
    ws.cell(row=shr, column=2, value=f"=B{drg}/B{ben}").number_format = PCT1
    ws.cell(row=rec, column=2, value=f"=B{swt}-B{cur}").number_format = MONEY
    dr = rec + 2
    ws.cell(row=dr, column=1, value=DISCLAIMER).alignment = WRAP
    ws.column_dimensions["A"].width = 58
    for col in range(2, 15):
        ws.column_dimensions[get_column_letter(col)].width = 20
    wb.save(path)
    return path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "fee_drag_template.xlsx")
    print(build(out))
