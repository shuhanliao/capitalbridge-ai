"""Deterministic FY2025 financial analysis. Monetary amounts are in USD millions."""

from dataclasses import dataclass
from pathlib import Path
import json
import math
from itertools import combinations


CASES = {item["id"]: item for item in json.loads(
    (Path(__file__).parent / "data" / "cases.json").read_text(encoding="utf-8")
)}
FRED_URL = "https://fred.stlouisfed.org/series/DGS10"
HORIZON = 5


@dataclass(frozen=True)
class Input:
    key: str
    label: str
    unit: str
    minimum: float
    maximum: float
    default: float
    hint: str


INPUTS = (
    Input("growth", "Annual sales growth", "%", -50, 50, 3, "Applied for five forecast years."),
    Input("wacc", "Discount rate (WACC)", "%", 1, 50, 9, "Illustrative hurdle rate. The Treasury reference is shown separately."),
    Input("terminal", "Terminal growth", "%", -5, 10, 2, "Must be lower than the discount rate."),
    Input("tax", "Forecast tax rate", "%", 0, 55, 25, "Applied to operating income in the cash flow forecast."),
    Input("working_capital", "Working capital on incremental sales", "%", 0, 40, 5, "Applied to each change in annual sales."),
    Input("multiple", "EV / EBITDA multiple", "×", 0.1, 100, 12, "Illustrative unless you supply a dated comparable source."),
    Input("exposure", "Debt that reprices", "%", 0, 100, 25, "Share of interest-bearing debt assumed to reprice during the year."),
    Input("shock", "Interest rate increase", "bp", 0, 2000, 100, "100 basis points equals one percentage point."),
    Input("ebit_decline", "Operating income decline", "%", 0, 100, 0, "Applied to operating income in the coverage stress."),
)

PRESETS = {
    "base": ("Base assumptions", {}),
    "downside": ("Combined downside", {"growth": -3, "wacc": 11, "terminal": 1, "exposure": 50, "shock": 250, "ebit_decline": 20}),
    "upside": ("Growth case", {"growth": 6, "wacc": 8, "terminal": 2.5, "exposure": 20, "shock": 50}),
}

METRIC_LABELS = {
    "sales_growth": ("Sales growth", "Reported sales ÷ previous reported sales − 1", "%"),
    "operating_margin": ("Operating margin", "Operating income ÷ sales", "%"),
    "current_ratio": ("Current ratio", "Current assets ÷ current liabilities", "×"),
    "quick_ratio": ("Quick ratio", "(Cash + short-term investments + receivables) ÷ current liabilities", "×"),
    "debt_equity": ("Debt / book equity", "Interest-bearing debt ÷ positive book equity", "×"),
    "debt_assets": ("Debt / assets", "Interest-bearing debt ÷ assets", "%"),
    "interest_coverage": ("Interest coverage", "Operating income ÷ interest expense", "×"),
    "cash_flow": ("Operating cash flow", "Reported cash flow from operating activities", "USD m"),
    "cfo_change": ("Operating cash flow change", "Current operating cash flow ÷ previous operating cash flow − 1", "%"),
}


def parse_inputs(args):
    """Read user-facing percentage inputs and preserve submitted values on validation failure."""
    preset = args.get("preset", "base")
    errors = []
    if preset not in PRESETS:
        errors.append("Choose a listed scenario.")
        preset = "base"
    overrides = PRESETS[preset][1]
    raw = {spec.key: args.get(spec.key, str(overrides.get(spec.key, spec.default))) for spec in INPUTS}
    values = {}
    for spec in INPUTS:
        try:
            number = float(raw[spec.key])
            if not math.isfinite(number) or not spec.minimum <= number <= spec.maximum:
                raise ValueError
        except (ValueError, OverflowError):
            errors.append(f"{spec.label} must be between {spec.minimum:g} and {spec.maximum:g} {spec.unit}.")
        else:
            values[spec.key] = number
    if "wacc" in values and "terminal" in values and values["wacc"] <= values["terminal"]:
        errors.append("Set terminal growth below the discount rate.")
    source = args.get("multiple_source", "").strip()
    if len(source) > 180:
        errors.append("The multiple source must be 180 characters or fewer.")
    return preset, raw, values, source, errors


def get_debt(case):
    return case["short_debt"] + case["current_debt"] + case["long_debt"]


def measures(case):
    debt = get_debt(case)
    return {
        "sales_growth": 100 * (case["sales"] / case["previous_sales"] - 1),
        "operating_margin": 100 * case["ebit"] / case["sales"],
        "current_ratio": case["current_assets"] / case["current_liabilities"],
        "quick_ratio": (case["cash"] + case["short_investments"] + case["receivables"]) / case["current_liabilities"],
        "debt_equity": debt / case["equity"] if case["equity"] > 0 else None,
        "debt_assets": 100 * debt / case["assets"],
        "interest_coverage": case["ebit"] / case["interest"],
        "cash_flow": case["cfo"],
        "cfo_change": 100 * (case["cfo"] / case["previous_cfo"] - 1),
    }


def forecast(case, a):
    """Use reported financial ratios to forecast free cash flow to the firm."""
    previous_sales = case["sales"]
    base_sales = previous_sales
    rows = []
    for year in range(1, HORIZON + 1):
        sales = previous_sales * (1 + a["growth"] / 100)
        ebit = sales * case["ebit"] / base_sales
        depreciation = sales * case["depreciation"] / base_sales
        capex = sales * case["capex"] / base_sales
        working_capital = (sales - previous_sales) * a["working_capital"] / 100
        cash = ebit * (1 - a["tax"] / 100) + depreciation - capex - working_capital
        rows.append({"year": year, "sales": sales, "ebit": ebit, "depreciation": depreciation,
                     "capex": capex, "working_capital": working_capital, "cash_flow": cash})
        previous_sales = sales
    return rows


def terminal_value(cash_flows, discount_rate, terminal_growth):
    discount = discount_rate / 100
    growth = terminal_growth / 100
    if discount <= growth or discount <= 0:
        return None
    period_value = sum(cash / (1 + discount) ** year for year, cash in enumerate(cash_flows, 1))
    terminal = cash_flows[-1] * (1 + growth) / (discount - growth) / (1 + discount) ** len(cash_flows)
    return period_value, terminal


def valuation(case, a):
    rows = forecast(case, a)
    cash = [row["cash_flow"] for row in rows]
    explicit_pv, terminal_pv = terminal_value(cash, a["wacc"], a["terminal"])
    enterprise = explicit_pv + terminal_pv
    net_debt = get_debt(case) - case["cash"]
    ebitda = case["ebit"] + case["depreciation"]
    ranges = sorted({max(0.1, a["multiple"] - 2), a["multiple"], a["multiple"] + 2})
    rates = [max(0.25, a["wacc"] - 2), max(0.5, a["wacc"] - 1), a["wacc"], a["wacc"] + 1, a["wacc"] + 2]
    growths = [a["terminal"] + step * 0.5 for step in range(-2, 3)]
    grid = []
    for rate in rates:
        values = [terminal_value(cash, rate, growth) for growth in growths]
        grid.append([sum(value) if value else None for value in values])
    return {
        "forecast": rows, "explicit_pv": explicit_pv, "terminal_pv": terminal_pv,
        "enterprise_value": enterprise, "equity_value": enterprise - net_debt, "net_debt": net_debt,
        "ebitda": ebitda, "multiple_values": [{"multiple": n, "enterprise": ebitda * n, "equity": ebitda * n - net_debt} for n in ranges],
        "rates": rates, "growths": growths, "sensitivity": grid,
    }


def credit_signals(case, a, metrics):
    debt = get_debt(case)
    extra_interest = debt * a["exposure"] / 100 * a["shock"] / 10_000
    stressed_ebit = case["ebit"] * (1 - a["ebit_decline"] / 100)
    stressed_interest = case["interest"] + extra_interest
    coverage = stressed_ebit / stressed_interest
    tests = (
        ("Liquidity", metrics["current_ratio"] < 1, "Current ratio below 1.0×."),
        ("Quick liquidity", metrics["quick_ratio"] < 0.5, "Quick ratio below 0.5×."),
        ("Book equity", case["equity"] <= 0, "Book equity is zero or negative."),
        ("Interest stress", coverage < 3, "Stressed interest coverage below 3.0×."),
        ("Cash flow trend", metrics["cfo_change"] < -10, "Operating cash flow fell by more than 10%."),
    )
    return {
        "debt": debt, "repricing_debt": debt * a["exposure"] / 100, "extra_interest": extra_interest,
        "stressed_ebit": stressed_ebit, "stressed_interest": stressed_interest, "stressed_coverage": coverage,
        "rules": [{"name": name, "flag": flag, "rule": rule} for name, flag, rule in tests],
    }


DCF_DRIVERS = ("growth", "wacc", "terminal", "tax", "working_capital")


def valuation_bridge(case, target):
    """Allocate the DCF movement from the base preset across changed assumptions."""
    base = {spec.key: spec.default for spec in INPUTS}
    drivers = tuple(key for key in DCF_DRIVERS if base[key] != target[key])
    count = len(drivers)
    values = {}
    for size in range(count + 1):
        for subset in combinations(drivers, size):
            inputs = {**base, **{key: target[key] for key in subset}}
            cash = [row["cash_flow"] for row in forecast(case, inputs)]
            parts = terminal_value(cash, inputs["wacc"], inputs["terminal"])
            if parts is None:
                return {"available": False, "reason": "An intermediate combination has terminal growth at or above WACC."}
            values[frozenset(subset)] = sum(parts)

    contributions = {}
    for driver in drivers:
        terms = []
        for subset, current in values.items():
            if driver in subset:
                continue
            size = len(subset)
            weight = 1 / (count * math.comb(count - 1, size))
            terms.append(weight * (values[subset | {driver}] - current))
        contributions[driver] = math.fsum(terms)
    change = values[frozenset(drivers)] - values[frozenset()]
    return {"available": True, "base_value": values[frozenset()], "change": change,
            "contributions": contributions, "evaluations": len(values),
            "residual": change - math.fsum(contributions.values())}


def analyze(case, assumptions, multiple_source=""):
    metrics = measures(case)
    return {
        "case": case, "inputs": assumptions, "metrics": metrics, "valuation": valuation(case, assumptions),
        "credit": credit_signals(case, assumptions, metrics),
        "multiple_source": multiple_source or "Illustrative scenario assumption. No market multiple is supplied.",
        "treasury_source": FRED_URL, "valuation_bridge": valuation_bridge(case, assumptions),
    }
