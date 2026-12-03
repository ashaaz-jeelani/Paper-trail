"""Ratio analysis, academic scores (Piotroski, Beneish, Altman) and CA-style red-flag checks.

Screener's balance sheet is condensed, so a few textbook inputs need proxies. Each one is
stated where it is used and listed in LIMITATIONS, so a reader can judge the result.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import numpy as np
import pandas as pd

from .screener import Company

LIMITATIONS = [
    "Current assets are taken as receivables + inventory + cash; Screener does not split other assets.",
    "Current liabilities are taken as Screener's 'Other Liabilities' (mostly trade payables and provisions).",
    "Capex is estimated as change in net block + change in CWIP + depreciation.",
    "Contingent liabilities, related-party transactions and auditor remarks are not in the export and are not checked.",
]


def _s(c: Company, k: str) -> pd.Series:
    return c.get(k)


def ratios(c: Company) -> pd.DataFrame:
    g = lambda k: _s(c, k)
    sales, npf, pbt = g("sales"), g("net_profit"), g("pbt")
    cogs = g("raw_material") - g("change_in_inventory") + g("power_fuel") + g("other_mfr")
    ebit = pbt + g("interest")
    equity = g("equity_capital") + g("reserves")
    cap_employed = equity + g("borrowings")
    ta = g("net_block") + g("cwip") + g("investments") + g("other_assets")
    ebitda = ebit + g("depreciation") - g("other_income")
    capex = g("net_block").diff() + g("cwip").diff() + g("depreciation")
    out = pd.DataFrame({
        "sales_growth": sales.pct_change(),
        "gross_margin": (sales - cogs) / sales,
        "ebitda_margin": ebitda / sales,
        "net_margin": npf / sales,
        "roe": npf / equity.rolling(2).mean(),
        "roce": ebit / cap_employed.rolling(2).mean(),
        "asset_turnover": sales / ta,
        "debtor_days": g("receivables") / sales * 365,
        "inventory_days": g("inventory") / cogs.replace(0, np.nan) * 365,
        "payable_days": g("other_liabilities") / cogs.replace(0, np.nan) * 365,
        "debt_equity": g("borrowings") / equity,
        "interest_cover": ebit / g("interest").replace(0, np.nan),
        "cfo_to_profit": g("cfo") / npf.replace(0, np.nan),
        "other_income_share": g("other_income") / pbt.replace(0, np.nan),
        "tax_rate": g("tax") / pbt.replace(0, np.nan),
        "cwip_to_block": g("cwip") / g("net_block"),
        "fcf": g("cfo") - capex,
        "eps": npf / c.shares_cr,
        "pe": c.price / (npf / c.shares_cr),
    }).T
    return out


def piotroski(c: Company) -> pd.DataFrame:
    """Nine binary tests per year (year t against t-1). Score 0-9; 8-9 strong, 0-2 weak."""
    g = lambda k: _s(c, k)
    ta = g("net_block") + g("cwip") + g("investments") + g("other_assets")
    npf, cfo, sales = g("net_profit"), g("cfo"), g("sales")
    cogs = g("raw_material") - g("change_in_inventory") + g("power_fuel") + g("other_mfr")
    roa = npf / ta.shift(1)
    lev = g("borrowings") / ta
    curr = (g("receivables") + g("inventory") + g("cash")) / g("other_liabilities")
    gm = (sales - cogs) / sales
    turn = sales / ta.shift(1)
    tests = pd.DataFrame({
        "ROA positive": roa > 0,
        "Operating cash flow positive": cfo > 0,
        "ROA improving": roa.diff() > 0,
        "Cash flow exceeds profit": cfo > npf,
        "Leverage falling": lev.diff() < 0,
        "Liquidity improving": curr.diff() > 0,
        "No new shares issued": c.shares_cr.diff() <= 1e-9,
        "Gross margin improving": gm.diff() > 0,
        "Asset turnover improving": turn.diff() > 0,
    }).T.astype(int)
    tests = tests[c.years[2:]]          # needs two prior years for the diffs
    tests.loc["F-score"] = tests.sum()
    return tests


BENEISH_W = {"DSRI": .92, "GMI": .528, "AQI": .404, "SGI": .892, "DEPI": .115, "SGAI": -.172, "TATA": 4.679, "LVGI": -.327}


def beneish(c: Company) -> pd.DataFrame:
    """8-variable Beneish M-score. Above -1.78 suggests likely earnings manipulation."""
    g = lambda k: _s(c, k)
    sales = g("sales")
    cogs = g("raw_material") - g("change_in_inventory") + g("power_fuel") + g("other_mfr")
    ta = g("net_block") + g("cwip") + g("investments") + g("other_assets")
    ca = g("receivables") + g("inventory") + g("cash")
    ppe = g("net_block")
    gm = (sales - cogs) / sales
    dep = g("depreciation")
    sga = g("employee") + g("selling_admin")
    v = pd.DataFrame({
        "DSRI": (g("receivables") / sales) / (g("receivables") / sales).shift(1),
        "GMI": gm.shift(1) / gm,
        "AQI": (1 - (ca + ppe + g("investments")) / ta) / (1 - (ca + ppe + g("investments")) / ta).shift(1),
        "SGI": sales / sales.shift(1),
        "DEPI": (dep / (dep + ppe)).shift(1) / (dep / (dep + ppe)),
        "SGAI": (sga / sales) / (sga / sales).shift(1),
        "TATA": (g("net_profit") - g("cfo")) / ta,
        "LVGI": ((g("other_liabilities") + g("borrowings")) / ta) / ((g("other_liabilities") + g("borrowings")) / ta).shift(1),
    }).T
    v = v[c.years[1:]]
    v.loc["M-score"] = -4.84 + sum(BENEISH_W[k] * v.loc[k] for k in BENEISH_W)
    return v


def altman(c: Company) -> pd.DataFrame:
    """Altman Z''-score for emerging markets. Safe above 5.85, distress below 4.35."""
    g = lambda k: _s(c, k)
    ta = g("net_block") + g("cwip") + g("investments") + g("other_assets")
    wc = g("receivables") + g("inventory") + g("cash") - g("other_liabilities")
    x = pd.DataFrame({
        "X1 working capital / assets": wc / ta,
        "X2 retained earnings / assets": g("reserves") / ta,
        "X3 EBIT / assets": (g("pbt") + g("interest")) / ta,
        "X4 book equity / liabilities": (g("equity_capital") + g("reserves")) / (g("borrowings") + g("other_liabilities")),
    }).T
    x.loc["Z''-score"] = 3.25 + 6.56 * x.iloc[0] + 3.26 * x.iloc[1] + 6.72 * x.iloc[2] + 1.05 * x.iloc[3]
    return x


@dataclass
class Flag:
    key: str
    title: str
    severity: str        # "high" | "medium"
    evidence: str
    since: int | None = None


def red_flags(c: Company) -> list[Flag]:
    r, g, y = ratios(c), (lambda k: _s(c, k)), c.years
    last, flags = y[-1], []
    add = lambda *a, **k: flags.append(Flag(*a, **k))
    w5 = y[-5:]

    # 1. Profit not turning into cash
    cfo5, np5 = g("cfo")[w5].sum(), g("net_profit")[w5].sum()
    conv = cfo5 / np5 if np5 > 0 else np.nan
    if conv < 0.7:
        add("cash_conversion", "Profits are not turning into cash", "high" if conv < 0.4 else "medium",
            f"Operating cash flow over FY{w5[0]}-FY{last} was ₹{cfo5:,.0f} cr against net profit of ₹{np5:,.0f} cr, a conversion of {conv:.0%}.")
    # 2. Receivables growing faster than sales
    dd = r.loc["debtor_days"]
    if dd[last] > 1.4 * dd[y[-4]] and dd[last] > 75:
        add("receivable_days", "Customers are taking far longer to pay", "high" if dd[last] > 2 * dd[y[-4]] else "medium",
            f"Debtor days rose from {dd[y[-4]]:.0f} in FY{y[-4]} to {dd[last]:.0f} in FY{last}.", since=_first(dd > 1.3 * dd[y[0]]))
    # 3. Inventory piling up
    idays = r.loc["inventory_days"]
    if idays[last] > 1.4 * idays[y[-4]] and idays[last] > 90:
        add("inventory_days", "Inventory is building up", "medium", f"Inventory days rose from {idays[y[-4]]:.0f} to {idays[last]:.0f} over three years.")
    # 4. Other income propping up profit
    ois = r.loc["other_income_share"]
    if ois[last] > 0.25:
        add("other_income", "A large share of profit comes from other income", "high" if ois[last] > 0.4 else "medium",
            f"Other income was {ois[last]:.0%} of profit before tax in FY{last}, against {ois[y[0]]:.0%} in FY{y[0]}.", since=_first(ois > 0.2))
    # 5. Capital work in progress that never finishes
    cw = r.loc["cwip_to_block"]
    if cw[last] > 0.3 and g("cwip")[last] > g("cwip")[y[-4]] * 1.5:
        add("cwip_buildup", "Capital work in progress keeps growing", "medium",
            f"CWIP grew from ₹{g('cwip')[y[-4]]:,.0f} cr to ₹{g('cwip')[last]:,.0f} cr in three years, now {cw[last]:.0%} of net block.")
    # 6. Debt growing faster than the business
    b0, b1 = g("borrowings")[y[-6]], g("borrowings")[last]
    sg = g("sales")[last] / g("sales")[y[-6]]
    equity_last = g("equity_capital")[last] + g("reserves")[last]
    bg = b1 / b0 if b0 > 0 else (np.inf if b1 > 0.1 * equity_last else 0.0)   # debt from (almost) nothing only counts if material
    if bg > 1.5 and bg > 1.5 * sg:
        add("debt_outpacing_sales", "Borrowings are growing much faster than sales", "high" if bg > 3 * sg else "medium",
            f"Over five years borrowings grew {bg:.1f}x while sales grew {sg:.1f}x." if np.isfinite(bg)
            else f"Borrowings went from nil to ₹{b1:,.0f} cr in five years while sales grew {sg:.1f}x.")
    # 7. Unusually low tax
    tr = r.loc["tax_rate"]
    if g("pbt")[last] > 0 and tr[w5].mean() < 0.15:
        add("low_tax_rate", "Effective tax rate is unusually low", "medium",
            f"Average tax rate over the last five years was {tr[w5].mean():.0%}, against a statutory rate near 25%.")
    # 8. Dilution
    sh = c.shares_cr
    if sh[last] > 1.1 * sh[y[-6]]:
        add("equity_dilution", "Shareholders are being diluted", "medium", f"Share count rose {sh[last] / sh[y[-6]] - 1:.0%} in five years.")
    # 9. Dividends paid without operating cash
    bad = [yr for yr in y if g("cfo")[yr] < 0 and g("dividend")[yr] > 0]
    if bad:
        add("dividend_without_cash", "Dividends paid in years with negative operating cash flow", "high",
            f"Dividends were paid in FY{', FY'.join(map(str, bad))} while operating cash flow was negative.", since=bad[0])
    # 10. Profit up, cash flow down
    # only a problem when cash is actually lagging profit over the window, not when a cash-rich business has a soft year
    div_years = [yr for yr in w5[1:] if g("net_profit").diff()[yr] > 0 and g("cfo").diff()[yr] < 0]
    run = _longest_run(div_years, w5)
    profit_up = g("net_profit")[last] > g("net_profit")[w5[0]]
    if profit_up and conv < 0.9 and (run >= 2 or cfo5 < 0.25 * np5):
        add("profit_cash_divergence", "Profit and operating cash flow are moving apart", "high",
            f"Net profit rose from ₹{g('net_profit')[w5[0]]:,.0f} cr to ₹{g('net_profit')[last]:,.0f} cr while operating cash flow went from ₹{g('cfo')[w5[0]]:,.0f} cr to ₹{g('cfo')[last]:,.0f} cr.")
    # 11. Soft assets (capitalised costs, advances) ballooning
    soft = g("other_assets") - g("receivables") - g("inventory") - g("cash")
    ta = g("net_block") + g("cwip") + g("investments") + g("other_assets")
    if (soft / ta)[last] > 1.5 * (soft / ta)[y[-6]] and (soft / ta)[last] > 0.1:
        add("soft_assets", "Hard-to-verify assets are growing", "medium",
            f"Other assets outside receivables, inventory and cash went from {(soft / ta)[y[-6]]:.0%} to {(soft / ta)[last]:.0%} of total assets in five years.")
    # 12. Interest cover
    ic = r.loc["interest_cover"]
    if ic[last] < 2:
        add("interest_cover", "Thin interest cover", "high" if ic[last] < 1.2 else "medium", f"EBIT covers interest {ic[last]:.1f} times in FY{last}.")
    # 13. Scores
    m = beneish(c).loc["M-score"]
    if m[last] > -1.78:
        add("beneish", "Beneish M-score signals likely earnings manipulation", "high",
            f"M-score is {m[last]:.2f} in FY{last} (threshold -1.78), above the threshold since FY{_first(m > -1.78)}.", since=_first(m > -1.78))
    else:
        past = [int(yr) for yr, v in m.items() if v > -1.78]
        if past:
            add("beneish_history", "Earlier years show earnings manipulation signals", "medium",
                f"The Beneish M-score was above the −1.78 threshold in FY{', FY'.join(map(str, past))} (peak {m.max():.2f}), "
                f"though it is {m[last]:.2f} in FY{last}.", since=past[0])
    z = altman(c).loc["Z''-score"]
    if z[last] < 4.35:
        add("altman_distress", "Altman Z''-score is in the distress zone", "high", f"Z''-score is {z[last]:.2f} in FY{last} (distress below 4.35).")
    return flags


def _first(mask: pd.Series):
    hit = mask[mask.fillna(False).astype(bool)]
    return int(hit.index[0]) if len(hit) else None


def _longest_run(hits, years):
    best = cur = 0
    for yr in years:
        cur = cur + 1 if yr in hits else 0
        best = max(best, cur)
    return best


def summary(c: Company) -> dict:
    pf, bn, az, fl = piotroski(c), beneish(c), altman(c), red_flags(c)
    last = c.years[-1]
    return {"piotroski": int(pf.loc["F-score", last]), "beneish": float(bn.loc["M-score", last]),
            "altman": float(az.loc["Z''-score", last]), "flags": [asdict(f) for f in fl]}
