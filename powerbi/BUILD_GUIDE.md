# Paper Trail: Power BI dashboard build guide

All files are in `C:\Users\user\Claude\equity-forensics\powerbi\`. Paper Trail rewrites them after every analysis, so the dashboard updates with **Home > Refresh**.

## 1. Load the six tables

For each file below: **Home > Get data > Text/CSV**, paste the path into **File path**, click **Next**, then **Load** (or **Create**).

```
C:\Users\user\Claude\equity-forensics\powerbi\companies.csv
C:\Users\user\Claude\equity-forensics\powerbi\valuation.csv
C:\Users\user\Claude\equity-forensics\powerbi\red_flags.csv
C:\Users\user\Claude\equity-forensics\powerbi\financials.csv
C:\Users\user\Claude\equity-forensics\powerbi\scores.csv
C:\Users\user\Claude\equity-forensics\powerbi\value_distribution.csv
```

(`ratios.csv` is optional: every ratio by year, for your own visuals.)

## 2. Check the relationships

1. Click the **Model view** icon (third icon on the left bar).
2. Power BI usually links the tables on `company` by itself. Make sure there is a line from **companies[company]** to the `company` column of each other table: one-to-many, from `companies` outwards, single direction.
3. If a link is missing, drag `company` from `companies` onto `company` in the other table.

## 3. Fix the year columns

In **Data view**, for `fiscal_year` in **financials** and **scores**: **Column tools > Summarization > Don't summarize**. This stops Power BI from adding the years together.

In **valuation**, set `prob_above_price`, `implied_growth`, `wacc`, `cost_of_equity`, `debt_weight`, `cost_of_debt` and `terminal_growth` to **Percentage** (**Column tools > Format**).

## 4. Theme

**View > Themes > Customize current theme**: first colour `#0A2240` (navy), second `#B08D47` (gold), third `#6F9FD8` (light blue). Page background white.

## 5. Build the page (Report view)

Rename the page **Forensic overview**. Place these visuals:

| # | Visual | Fields | Notes |
|---|---|---|---|
| 1 | **Slicer** (top left) | companies[company] | Format > Slicer settings > Style: **Tile**, Single select **on** |
| 2 | **Card** | companies[forensic_rating] | Title "Forensic rating" |
| 3 | **Card** | companies[flags] | Title "Red flags" (Sum is fine: one row per company) |
| 4 | **Card** | companies[beneish_m] | Title "Beneish M-score" |
| 5 | **Card** | valuation[median] | Title "Median value (₹)" |
| 6 | **Card** | valuation[price] | Title "Share price (₹)" |
| 7 | **Card** | valuation[prob_above_price] | Title "P(value > price)" |
| 8 | **Clustered column chart** | X: financials[fiscal_year] · Y: net_profit_cr and operating_cash_flow_cr | Title "Net profit vs operating cash flow, ₹ cr". This is the key forensic chart |
| 9 | **Line chart** | X: scores[fiscal_year] · Y: scores[value] | Filters pane: scores[score] = **Beneish M-score**. Analytics pane (magnifier icon) > **Constant line** = -1.78, red, label "Manipulation threshold" |
| 10 | **Column chart** | X: value_distribution[bin_mid] · Y: value_distribution[share_of_runs] | Title "20,000 simulated valuations". X-axis type Continuous |
| 11 | **Table** | red_flags[severity], red_flags[title], red_flags[evidence] | Turn on Word wrap for values; widen the evidence column |

Suggested layout: slicer and the six cards across the top, the two charts (8 and 9) in the middle row, the distribution (10) and the red-flag table (11) at the bottom.

## 6. Save

**File > Save as** → `C:\Users\user\Claude\equity-forensics\powerbi\Paper Trail Dashboard.pbix`

## 7. For the videos

Select **Vakrangee** in the slicer (its Beneish line shows the FY2018 to FY2020 breaches), then take a screenshot with **Win + Shift + S** and save it as `C:\Users\user\Claude\equity-forensics\powerbi\dashboard.png`. A second one with TCS selected is useful too (`dashboard-tcs.png`).

## Updating later

Analyse a new company in Paper Trail, then open this .pbix and press **Home > Refresh**.
