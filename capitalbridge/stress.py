"""Request-local, exact-decimal coverage stress in a common currency unit."""
from decimal import Decimal, InvalidOperation, localcontext
import json


AMOUNTS = ("operating_income", "interest_expense", "repricing_debt")
SCALES = {"USD": 1, "USD thousands": 1000, "USD millions": 1000000}
LOSSES = (0, 10, 25, 50)
SHOCKS = (0, 100, 300, 500, 1000)
FIELDS = {"name", "source", "unit", "target", *AMOUNTS}


def unique_object(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"Repeated field: {key}.")
        data[key] = value
    return data


def read_case(raw):
    try:
        data = json.loads(raw, object_pairs_hook=unique_object, parse_float=Decimal)
    except (ValueError, RecursionError, InvalidOperation) as error:
        raise ValueError("Enter one valid JSON object with unique field names.") from error
    if not isinstance(data, dict) or set(data) != FIELDS:
        raise ValueError("Use exactly these fields: " + ", ".join(sorted(FIELDS)) + ".")
    for key in ("name", "source"):
        if not isinstance(data[key], str) or not 1 <= len(data[key].strip()) <= 180:
            raise ValueError(f"Enter 1 to 180 characters for {key}.")
    if not isinstance(data["unit"], str) or data["unit"] not in SCALES:
        raise ValueError("Choose USD, USD thousands or USD millions.")
    for key in (*AMOUNTS, "target"):
        try:
            n = Decimal(str(data[key]))
        except InvalidOperation as error:
            raise ValueError(f"Enter a finite number for {key}.") from error
        if not n.is_finite() or n.copy_abs() > 10**12 or n.as_tuple().exponent < -6:
            raise ValueError(f"{key} must be finite, at most 1 trillion in magnitude, with at most six decimal places.")
        if key != "operating_income" and n < 0:
            raise ValueError(f"{key} must be nonnegative.")
        if key == "target" and not 0 < n <= 100:
            raise ValueError("Coverage target must be above zero and at most 100.")
        data[key] = n if n else Decimal(0)
    return data


def evaluate(case):
    with localcontext() as ctx:
        ctx.prec = 60
        scale = SCALES[case["unit"]]
        income, interest, principal = [case[k] * scale for k in AMOUNTS]
        target = case["target"]
        frontier, grid = [], []
        for loss in LOSSES:
            stressed = income - abs(income) * loss / 100
            headroom = stressed - target * interest
            if headroom < 0:
                state, boundary = "already_below", None
            elif principal == 0:
                state, boundary = "no_rate_exposure", None
            else:
                state = "finite_boundary"
                boundary = str(headroom * 10000 / (target * principal))
            frontier.append(dict(loss_pct=loss, status=state, boundary_bp=boundary))
            for shock in SHOCKS:
                expense = interest + principal * shock / 10000
                margin = stressed - target * expense
                grid.append(dict(loss_pct=loss, shock_bp=shock, headroom_usd=str(margin),
                                 coverage=str(stressed / expense) if expense else None,
                                 below_threshold=margin < 0))
        return {"frontier": frontier, "grid": grid}
