"""Export preserved measurements and verify financial outputs independently."""

from decimal import Decimal, localcontext
from pathlib import Path
from argparse import ArgumentParser
import csv
import json
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))

from capitalbridge import __version__
from capitalbridge.analysis import CASES, PRESETS, analyze, parse_inputs

parser = ArgumentParser(description="Reproduce the six public case scenarios.")
parser.add_argument("--out", type=Path, required=True)
out = parser.parse_args().out
out.mkdir(parents=True, exist_ok=True)
D = lambda n: Decimal(str(n))


def independent(case, args):
    with localcontext() as ctx:
        ctx.prec = 40
        sales, ebit, dep, capex = [D(case[key]) for key in ("sales", "ebit", "depreciation", "capex")]
        g, wacc, tg, tax, wc = [D(args[key])/100 for key in ("growth", "wacc", "terminal", "tax", "working_capital")]
        discounted = []
        for period in range(1, 6):
            factor = (1+g)**period
            nwc = sales * (factor - (1+g)**(period-1)) * wc
            annual = (ebit*(1-tax)+dep-capex)*factor - nwc
            discounted.append(annual/(1+wacc)**period)
        tv_pv = discounted[-1]*(1+tg)/(wacc-tg)
        total = sum(discounted)+tv_pv
        debt = sum(D(case[key]) for key in ("short_debt", "current_debt", "long_debt"))
        extra = debt * D(args["exposure"]) * D(args["shock"]) / 1_000_000
        icr = ebit*(1-D(args["ebit_decline"])/100) / (D(case["interest"])+extra)
        return {
            "sales_growth_pct": D(100)*(sales-D(case["previous_sales"]))/D(case["previous_sales"]),
            "operating_margin_pct": 100*ebit/sales,
            "current_ratio": D(case["current_assets"])/D(case["current_liabilities"]),
            "quick_ratio": sum(D(case[k]) for k in ["cash","short_investments","receivables"])/D(case["current_liabilities"]),
            "dcf_ev_m": total, "dcf_equity_m": total-debt+D(case["cash"]),
            "multiple_ev_m": (ebit+dep)*D(args["multiple"]),
            "incremental_interest_m": extra, "stressed_coverage": icr,
        }


replays = []
checks = []
forecast_rows = []
matrix_rows = []
for id, case in CASES.items():
    for preset in PRESETS:
        args = parse_inputs({"preset":preset})[2]
        result = analyze(case,args)
        m, v, c = result["metrics"], result["valuation"], result["credit"]
        actual = {
            "sales_growth_pct": m["sales_growth"], "operating_margin_pct": m["operating_margin"],
            "current_ratio": m["current_ratio"], "quick_ratio": m["quick_ratio"],
            "dcf_ev_m":v["enterprise_value"], "dcf_equity_m":v["equity_value"],
            "multiple_ev_m": next(row["enterprise"] for row in v["multiple_values"] if row["multiple"]==args["multiple"]),
            "incremental_interest_m":c["extra_interest"], "stressed_coverage":c["stressed_coverage"],
        }
        reference = independent(case,args)
        checks.extend({"case":case["ticker"], "scenario":preset, "measure":k, "app":f"{x:.10f}",
                       "decimal_reference":f"{reference[k]:.10f}", "absolute_error":f"{abs(D(x)-reference[k]):.4E}"}
                      for k,x in actual.items())
        assert all(abs(D(x)-reference[k]) < D("0.0000001") for k,x in actual.items())
        replays.append({"case":case["ticker"],"scenario":preset,**{k:f"{x:.4f}" for k,x in actual.items()},
                        "flags":" / ".join(rule["name"] for rule in c["rules"] if rule["flag"])})
        forecast_rows.extend({"case":case["ticker"],"scenario":preset,**row} for row in v["forecast"])
        if preset=="base":
            for idx, wacc in enumerate(v["rates"]):
                matrix_rows.extend({"case":case["ticker"],"wacc":wacc,"terminal_growth":g,"enterprise_value_m":val}
                                   for g,val in zip(v["growths"],v["sensitivity"][idx]))
        (out/f"{case['ticker']}_{preset}.json").write_text(json.dumps({"version":__version__,"analysis":result},indent=2)+"\n")
for name, rows in [("情景复现.csv",replays),("独立复算.csv",checks),("现金流预测.csv",forecast_rows),("估值敏感性.csv",matrix_rows)]:
    with (out/name).open("w",encoding="utf-8-sig",newline="") as file:
        writer=csv.DictWriter(file,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
print(f"{len(replays)} case/scenario combinations and {len(checks)} Decimal comparisons passed.")
