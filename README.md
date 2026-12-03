# Paper Trail

**Forensic equity analysis. Every number, followed back to its source.**

Paper Trail turns a company's Screener.in Excel export into an institutional-format research note: fifteen accounting red-flag checks, the Beneish, Piotroski and Altman scores, a ten-year DCF run 20,000 times as a Monte Carlo simulation, a reverse DCF, and an investment summary written by Claude in which every figure is checked against the data. Every run also writes seven tables for a Power BI dashboard.

**Author:** Ashaaz Jeelani · CA Finalist · Actuarial Science

![Power BI dashboard for Vakrangee](powerbi/dashboard.png)

## Why this exists

Reported profit is an accounting estimate; operating cash flow is much harder to shape. Most stock screens rank companies on earnings and multiples, so a business whose profit is drifting away from its cash can screen well until it fails. Paper Trail runs the checks an auditor would run on that gap (receivables outgrowing sales, costs parked in capital work in progress, dividends paid without operating cash, profit propped up by other income) and sets the findings beside a valuation that states its uncertainty as a range.

## How it works

```mermaid
flowchart LR
    A[Screener.in export<br/>10 years of P&L, balance sheet, cash flow] --> P[Parser]
    P --> K[15 red-flag checks]
    P --> S[Beneish · Piotroski · Altman Z'']
    P --> V[DCF + Monte Carlo<br/>+ reverse DCF]
    K & S & V --> C[Claude summary] --> X[Figure check]
    K & S & V & X --> H[Research note HTML + JSON]
    K & S & V --> B[Power BI tables]
```

| Module | Role |
|---|---|
| `eqf/screener.py` | Reads the Screener "Data Sheet" by label, so layout changes do not break it |
| `eqf/forensics.py` | Ratios, the three academic scores and the fifteen red-flag checks, each with its evidence |
| `eqf/valuation.py` | Company-specific WACC (own borrowing cost, market-value weights), terminal ROIC, 20,000-path Monte Carlo, reverse DCF, sensitivity grid |
| `eqf/narrative.py` | Sends only the computed facts to Claude, then extracts every number from the reply and matches it to those facts; untraceable figures trigger a rewrite, and any that remain are disclosed |
| `eqf/report.py` | Renders the institutional-format research note |
| `eqf/powerbi.py` | Writes seven tidy CSV tables for Power BI |
| `eqf/app.py` | The Paper Trail desktop app: upload, live pipeline, results, downloads |

## Proof that it works

**Planted answer key.** `samples/make_samples.py` builds two fictional companies in Screener's exact layout, with every balance sheet balancing and every cash flow tying. Mirage Textiles starts booking revenue it never collects in FY2021; Northwind Industries is clean. The engine finds all 11 planted flags in Mirage, none in Northwind, and the Beneish M-score crosses the manipulation threshold in FY2021, the year the fraud begins.

**Real companies (Screener.in data).**

| Company | Rating | Flags | Note |
|---|---|---|---|
| Vakrangee | High risk | 3 | Beneish above −1.78 in FY2018–FY2020 (peak +1.99); dividends paid in four years of negative operating cash; other income 44% of PBT |
| HDFC AMC | Low risk | 1 | One-year Beneish breach in FY2023 (−0.93) |
| TCS | Low risk | 0 | Cash flow tracks profit; price implies 12.2% growth |

Running on real data also exposed weaknesses the samples could not (a single discount rate for every company, a margin cap below an asset manager's 79%, a false alarm on a cash-rich utility, a Windows file lock); each was fixed and is now covered by the 18 tests in `tests/`.

## Run it

Requires Python 3.10+.

```bash
pip install -r requirements.txt
python -m eqf app                 # the Paper Trail app in your browser
python -m eqf data/*.xlsx         # or the command line, for any number of files
python -m pytest -q               # 18 tests
```

To analyse a company: open its page on screener.in, click **Export to Excel**, then drop the file into the app (or save it in `data/`). Options: `--narrative` for the Claude summary, `--ke 0.12` cost of equity, `--tg 0.05` terminal growth, `--wacc` to override the computed WACC.

**Claude key (optional).** Set `ANTHROPIC_API_KEY`, or create `settings.local.json` (git-ignored) containing `{"anthropic_api_key": "..."}`. Without a key, the note uses computed key points instead of a written summary.

On Windows, `Run Paper Trail (batch).bat` analyses everything in `data/` and opens the reports. The Power BI build steps are in `powerbi/BUILD_GUIDE.md`, and the full method is in `docs/Paper Trail - How It Works.pdf`.

## Limitations

Screener's balance sheet is condensed, so current assets, current liabilities and capex are proxied; the proxies are listed in every report. Contingent liabilities, related-party transactions, pledged shares and auditor remarks are not in the export and are not checked. Banks and NBFCs need a different model. The cost of equity is an assumption, not a market estimate. Nothing here is investment advice.
