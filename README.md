# CapitalBridge AI

## Software citation

Liao, S. (2026). *CapitalBridge AI v0.3.0* (Version 0.3.0) [Computer software]. Zenodo. [https://doi.org/10.5281/zenodo.24746889](https://doi.org/10.5281/zenodo.24746889)

The [official GitHub repository](https://github.com/shuhanliao/capitalbridge-ai) hosts the development history. The [v0.3.0 release](https://github.com/shuhanliao/capitalbridge-ai/releases/tag/v0.3.0) and the Zenodo record distribute the source ZIP, offline bundle and SHA-256 manifest.


CapitalBridge AI is a local browser tool for analyzing the reported finances of two listed companies and exploring financing and valuation assumptions. Version 0.3.0 includes financial health, discounted cash flow, a configurable EV/EBITDA multiple comparison, interest-rate stress, and HTML and JSON reports.

## Start on this computer

Use CPython 3.12 and a current desktop browser. Copy the entire folder before installing. If the delivery includes `wheelhouse/`, you can install the pinned dependencies without an internet connection. The app binds to `127.0.0.1` and uses bundled financial data at runtime.

On Windows PowerShell, open this folder and run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-index --find-links wheelhouse -r requirements.lock
.\.venv\Scripts\python.exe -m capitalbridge
```

On macOS or Linux, open this folder in a terminal and run:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install --no-index --find-links wheelhouse -r requirements.lock
.venv/bin/python -m capitalbridge
```

For a source checkout without bundled wheels, use `-m pip install -r requirements.lock` in the virtual environment. If the port is in use, pass `--port 8770`. Open <http://127.0.0.1:8765> or the URL shown in the terminal. Stop the server with Ctrl+C.

## Try a case

1. Open The Home Depot. Expand the metric formulas and compare the operating cash flow in FY2024 and FY2025.
2. Select Lowe’s or The Home Depot and use **Recalculate**. Choose **Combined downside** and compare the DCF range, interest expense and stressed coverage.
3. Adjust the discount rate, terminal growth or repricing assumptions. Review the sensitivity table and download the HTML and JSON reports. HTML opens as a standalone file, and JSON includes the reported inputs and forecasts for replay.
4. Follow a source link when you want to check the filing. Those links require internet access and are opened only when selected.

## Verify the software

Run `python -m unittest discover -s tests -v` followed by `python tools/smoke.py` with the virtual environment's Python. The smoke test starts the local HTTP process, checks a case, exports HTML and JSON, and stops the process. The GitHub Actions workflow provides the test matrix for remote runs. Use `python tools/replay.py --out replay-results` to regenerate the six case/scenario JSON files, independent Decimal comparisons and result tables.

The wheel bundle uses CPython 3.12 builds for Windows and macOS on x64/Arm64, and for Linux x64/Arm64 on supported glibc or musl distributions. Platform-specific execution evidence is provided with delivery. A compatible wheel does not show that Windows or Linux was run.

## Data and forecast scope

The two cases use FY2025 financial statement facts from SEC filings. See [data sources and field notes](capitalbridge/data/SOURCES.md). The five-year discounted cash flow assumes stable expense and investment ratios. The displayed multiple defaults to an illustrative input, and the two issuers are an operating peer comparison. The interest-rate stress uses user-entered repricing exposure. This version has no credit scoring model or bank-account integration. Listed-company results describe these cases, and SME applicability remains to be validated.

[Third-party notices](third_party/NOTICE.txt) cover the included libraries. The original project materials are available for public download with all rights reserved. Third-party components retain their respective licenses.

### Explain a change in enterprise value

Select Combined downside and open Valuation. The bridge compares the current inputs to the base preset. It evaluates every subset of the changed DCF inputs (at most 32 valuations for five inputs) and averages each input’s marginal change over all switch orders. HTML and JSON exports include the bridge. If a mixed set of assumptions makes the perpetuity undefined, both endpoint reports remain available and the bridge explains the missing decomposition. Contributions describe this model and the two endpoints.

### Run a case with your own financial data

Open Coverage stress lab at /stress. Start from a synthetic template and edit its JSON. Use the same annual period for operating income and interest expense. Repricing debt is the principal assumed exposed for the full year. Supply the data source, unit and target coverage. The dashboard reports 20 joint rate/income shocks and the rate shock at equality for four income conditions. The JSON download includes the inputs, unrounded decimal results and version. Inputs stay in the current request on the loopback server. Missing values, unknown fields and duplicate keys produce input errors. USD, USD thousands and USD millions are supported. Limits are one trillion per input amount and six decimal places. The import applies to interest-coverage stress. The DCF module retains its two dated public cases.
