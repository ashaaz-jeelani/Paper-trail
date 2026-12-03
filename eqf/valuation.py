"""Discounted cash flow valuation with a Monte Carlo layer and a reverse DCF.

Base case: revenue growth fades linearly from the recent trend to the terminal rate over
ten years; operating margin, reinvestment and tax rate come from the company's own history.
Monte Carlo: the same model run 20,000 times with growth, margin, discount rate and terminal
growth drawn from distributions calibrated to that history, giving a range of values and the
probability that the stock is worth more than its current price.
Reverse DCF: the ten-year growth rate the current price implies, solved by bisection.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import numpy as np

from .screener import Company

HORIZON = 10


@dataclass
class Inputs:
    revenue: float          # latest sales, Rs crore
    growth: float           # starting growth rate
    growth_sd: float
    margin: float           # EBIT margin excluding other income
    margin_sd: float
    reinvest: float         # (capex - depreciation + change in working capital) / change in sales
    tax: float
    wacc: float = 0.12      # weighted from the company's own capital structure (see calibrate)
    terminal_g: float = 0.05
    roic: float = 0.15      # terminal return on new capital: sets how much growth costs in reinvestment
    ke: float = 0.12        # cost of equity (user assumption)
    kd: float = 0.0         # pre-tax cost of debt, from interest / average borrowings
    weight_debt: float = 0.0
    net_debt: float = 0.0   # borrowings - cash - investments
    shares_cr: float = 1.0
    price: float = 0.0


def calibrate(c: Company, ke: float = 0.12, terminal_g: float = 0.05, wacc: float | None = None) -> Inputs:
    g = c.get
    y5 = c.years[-5:]
    sales = g("sales")
    growth = sales.pct_change()[y5]
    cagr = (sales[y5[-1]] / sales[c.years[-6]]) ** (1 / 5) - 1
    ebit_ex_oi = g("pbt") + g("interest") - g("other_income")
    margin = (ebit_ex_oi / sales)[y5]
    capex = g("net_block").diff() + g("cwip").diff() + g("depreciation")
    wc = g("receivables") + g("inventory") - g("other_liabilities")
    reinv_amt = (capex - g("depreciation") + wc.diff())[y5].sum()
    d_sales = sales[y5[-1]] - sales[c.years[-6]]
    reinvest = float(np.clip(reinv_amt / d_sales, 0.05, 2.0)) if d_sales > 0 else 0.3
    tax = float(np.clip((g("tax") / g("pbt"))[y5].mean(), 0.15, 0.30))
    last = y5[-1]
    net_debt = g("borrowings")[last] - g("cash")[last] - g("investments")[last]
    # WACC from market-value weights and the company's actual borrowing cost
    debt = g("borrowings")[last]
    avg_debt = (g("borrowings")[last] + g("borrowings")[c.years[-2]]) / 2
    kd = float(np.clip(g("interest")[last] / avg_debt, 0.05, 0.16)) if avg_debt > 0 else 0.0
    wd = float(debt / (debt + c.market_cap)) if debt > 0 else 0.0
    w = wacc if wacc is not None else (1 - wd) * ke + wd * kd * (1 - tax)
    # return on operating invested capital (excludes cash and investments), capped for asset-light businesses
    invested = g("net_block") + g("cwip") + g("receivables") + g("inventory") - g("other_liabilities")
    roic_hist = (ebit_ex_oi * (1 - tax) / invested.where(invested > 0))[y5].median()
    roic = float(np.clip(roic_hist if roic_hist == roic_hist else 0.40, w, 0.40))
    return Inputs(revenue=float(sales[y5[-1]]), growth=float(np.clip(cagr, -0.05, 0.30)), growth_sd=float(max(growth.std(), 0.04)),
                  margin=float(margin.median()), margin_sd=float(max(margin.std(), 0.025)), reinvest=reinvest, tax=tax,
                  wacc=float(w), terminal_g=terminal_g, roic=roic, ke=ke, kd=kd, weight_debt=wd, net_debt=float(net_debt), shares_cr=float(c.shares_cr.iloc[-1]), price=c.current_price)


def _value(rev0, g0, margin, reinvest, tax, wacc, tg, net_debt, shares, roic):
    """Vectorised over numpy arrays. Returns value per share in Rs."""
    rev0, g0, margin, reinvest, tax, wacc, tg, roic = np.broadcast_arrays(*map(np.asarray, (rev0, g0, margin, reinvest, tax, wacc, tg, roic)))
    pv, rev = np.zeros(g0.shape), rev0.astype(float)
    for t in range(1, HORIZON + 1):
        gt = g0 + (tg - g0) * (t - 1) / (HORIZON - 1)
        new = rev * (1 + gt)
        fcff = new * margin * (1 - tax) - reinvest * (new - rev)
        pv += fcff / (1 + wacc) ** t
        rev = new
    final = rev * (1 + tg)
    # terminal year: reinvestment rate = g / ROIC, where ROIC is the company's own (between WACC and 40%)
    tv_fcff = final * margin * (1 - tax) * (1 - tg / np.maximum(roic, wacc))
    pv += tv_fcff / (wacc - tg) / (1 + wacc) ** HORIZON
    equity = pv - net_debt
    return equity * 1e7 / (shares * 1e7)     # Rs crore / crore shares = Rs per share


def base_case(i: Inputs) -> float:
    return float(_value(i.revenue, i.growth, i.margin, i.reinvest, i.tax, i.wacc, i.terminal_g, i.net_debt, i.shares_cr, i.roic))


def monte_carlo(i: Inputs, n: int = 20000, seed: int = 7) -> dict:
    rng = np.random.default_rng(seed)
    g0 = np.clip(rng.normal(i.growth, i.growth_sd, n), -0.10, 0.40)
    m = np.clip(rng.normal(i.margin, i.margin_sd, n), -0.05, 0.95)
    wacc = np.maximum(rng.normal(i.wacc, 0.01, n), 0.06)
    tg = rng.uniform(i.terminal_g - 0.01, i.terminal_g + 0.01, n)
    tg = np.minimum(tg, wacc - 0.02)
    v = _value(i.revenue, g0, m, i.reinvest, i.tax, wacc, tg, i.net_debt, i.shares_cr, i.roic)
    pct = np.percentile(v, [5, 10, 25, 50, 75, 90, 95])
    span = pct[-1] - pct[0]
    hist, edges = np.histogram(v, bins=40, range=(pct[0] - span * .15, pct[-1] + span * .15))   # tails beyond shown range are left out, not piled up
    return {"n": n, "p5": pct[0], "p10": pct[1], "p25": pct[2], "p50": pct[3], "p75": pct[4], "p90": pct[5], "p95": pct[6],
            "prob_above_price": float((v > i.price).mean()), "hist": hist.tolist(), "edges": edges.tolist()}


def implied_growth(i: Inputs) -> float | None:
    """Starting growth rate (fading to terminal) that makes the DCF equal the current price."""
    f = lambda g: base_case(Inputs(**{**asdict(i), "growth": g})) - i.price
    lo, hi = -0.10, 0.80
    if f(lo) > 0 or f(hi) < 0:
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    return (lo + hi) / 2


def sensitivity(i: Inputs, tgs=(0.04, 0.045, 0.05, 0.055, 0.06)):
    waccs = tuple(round(i.wacc + d, 4) for d in (-0.02, -0.01, 0, 0.01, 0.02))
    return [[base_case(Inputs(**{**asdict(i), "wacc": w, "terminal_g": t})) for t in tgs] for w in waccs], list(waccs), list(tgs)


def run(c: Company, **kw) -> dict:
    i = calibrate(c, **kw)
    grid, ws, ts = sensitivity(i)
    return {"inputs": asdict(i), "base": base_case(i), "mc": monte_carlo(i), "implied_growth": implied_growth(i),
            "sensitivity": {"grid": grid, "wacc": ws, "terminal_g": ts}}
