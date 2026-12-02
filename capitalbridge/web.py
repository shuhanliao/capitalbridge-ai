"""Loopback-only presentation of the analysis engine and exports."""

from pathlib import Path
import json
from decimal import Decimal

from .stress import read_case, evaluate, SHOCKS

from flask import Flask, Response, jsonify, render_template, request

from . import __version__
from .analysis import CASES, FRED_URL, INPUTS, METRIC_LABELS, PRESETS, analyze, measures, parse_inputs


app = Flask(__name__)
app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]
app.config["MAX_CONTENT_LENGTH"] = 16_384


@app.after_request
def local_response_headers(response):
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if response.mimetype != "text/css":
        response.headers["Cache-Control"] = "no-store"
    return response


@app.template_filter("value")
def format_value(number, unit="", digits=2):
    if number is None:
        return "N/A"
    text = f"{number:,.{digits}f}"
    return text + (" " if unit.startswith("USD") else "") + unit


@app.get("/healthz")
def health():
    return jsonify(status="ok", version=__version__)


@app.get("/")
@app.get("/report.<format_name>")
def dashboard(format_name=None):
    case = CASES.get(request.args.get("case", "hd"))
    if case is None:
        return "Choose one of the listed companies.", 404
    if format_name not in (None, "html", "json"):
        return "Available report formats are HTML and JSON.", 404

    preset, raw, inputs, source, errors = parse_inputs(request.args)
    data = analyze(case, inputs, source) if not errors else None
    if format_name and errors:
        return jsonify(errors=errors), 400
    if format_name == "json":
        response = jsonify(version=__version__, scenario=PRESETS[preset][0], analysis=data)
        response.headers["Content-Disposition"] = f'attachment; filename="capitalbridge-{case["id"]}.json"'
        return response
    if format_name == "html":
        css = (Path(__file__).parent / "static" / "app.css").read_text(encoding="utf-8")
        response = Response(render_template("report.html", case=case, result=data, version=__version__,
                                            styles=css, labels=METRIC_LABELS, preset=PRESETS[preset][0],
                                            specs=INPUTS))
        response.headers["Content-Disposition"] = f'attachment; filename="capitalbridge-{case["id"]}.html"'
        return response

    peer = next(item for item in CASES.values() if item["id"] != case["id"])
    params = {"case": case["id"], "preset": preset, **raw}
    if source:
        params["multiple_source"] = source
    return render_template(
        "dashboard.html", case=case, cases=CASES, peer=peer, peer_metrics=measures(peer),
        result=data, specs=INPUTS, raw=raw, source=source, errors=errors, labels=METRIC_LABELS,
        presets=PRESETS, preset=preset, params=params, version=__version__, fred_url=FRED_URL,
    ), 400 if errors else 200


@app.route("/stress", methods=["GET", "POST"])
def stress_lab():
    examples = json.loads((Path(__file__).parent / "data" / "stress_examples.json").read_text(encoding="utf-8"))
    raw = request.form.get("case_json", "") if request.method == "POST" else json.dumps(
        examples.get(request.args.get("example"), examples["service"]), indent=2)
    error, result = None, None
    try:
        case = read_case(raw)
        result = evaluate(case)
    except ValueError as exc:
        error = str(exc)
    if request.form.get("export") == "json":
        if error:
            return jsonify(error=error), 400
        response = jsonify(version=__version__, inputs={key: str(value) if isinstance(value, Decimal) else value for key, value in case.items()}, results=result)
        response.headers["Content-Disposition"] = 'attachment; filename="coverage-stress.json"'
        return response
    return render_template("stress.html", raw=raw, result=result, error=error,
                           examples=examples, shocks=SHOCKS), 400 if error else 200
