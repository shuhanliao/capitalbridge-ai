# Financial inputs and provenance

The fixtures contain selected factual values in USD millions from the issuer filings below. They contain no full filing, third-party images, or company logos.

| Entity | Period end | Official source |
| --- | --- | --- |
| The Home Depot, Inc. | 2026-02-01 | [SEC Form 10-K, accession 0001628280-26-019436](https://www.sec.gov/Archives/edgar/data/354950/000162828026019436/hd-20260201.htm) |
| Lowe’s Companies, Inc. | 2026-01-30 | [SEC Form 10-K, accession 0000060667-26-000029](https://www.sec.gov/Archives/edgar/data/60667/000006066726000029/low-20260130.htm) |
| 10-year Treasury constant maturity | 2026-01-30 | [FRED DGS10](https://fred.stlouisfed.org/series/DGS10), 4.26% |

## Field extraction

| Fields | Extraction convention |
| --- | --- |
| sales, previous_sales, ebit, net_income | Net sales, operating income and net earnings from the consolidated income statements. Prior-year sales are as reported. |
| cfo, previous_cfo, capex, depreciation | Consolidated cash flow statements. Capex is normalized to a positive cash outflow. Home Depot D&A combines 3,514 depreciation and 607 intangible amortization. |
| cash, short_investments, receivables, inventory, current_assets, current_liabilities, assets | Consolidated balance sheets at year end. The Home Depot has no separate short-term investments line in the specified balance sheet and the normalized field is zero. |
| short_debt, current_debt, long_debt, equity | Separately reported short-term borrowings, current maturities and long-term debt. Operating lease liabilities shown separately are excluded. Equity is book equity, including Lowe’s deficit. |
| interest | The Home Depot's interest expense in the earnings statement and Lowe’s interest expense net of capitalized amounts, before interest income, in the Item 7 interest discussion. Differences are disclosed in the export. |
| treasury_yield_pct | Latest weekday value on or before each reporting date, used as scenario context. It is not WACC or an observed borrowing rate. |

Plain fiscal dates remain attached to the results because year lengths and acquisition effects differ. The cases were selected for public reproducibility within one industry. They do not represent private small businesses, and the fixtures are not a cross-industry sample.

Public artifacts use only the fixture fields and source citations. Reproducing third-party documents or data requires a separate permission check.
