"""Write the analysis as tidy CSV tables that Power BI (or Excel) loads directly.

Every run rewrites the full dataset for the companies analysed in that run, with fixed
file names, so a Power BI report built on these files picks up new companies on Refresh.
"""
from __future__ import annotations

import csv
from pathlib import Path

from . import forensics as F


def _w(path: Path, header: list[str], rows: list[list]):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def export(results, out="powerbi"):
    """results: list of (company, valuation_dict). Writes seven CSV files to `out`."""
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    comp, flags, fin, ratios, scores, val, dist = [], [], [], [], [], [], []
    for c, v in results:
        name, last = c.name, c.years[-1]
        fl, pf, bn, az, r = F.red_flags(c), F.piotroski(c), F.beneish(c), F.altman(c), F.ratios(c)
        hi = sum(f.severity == "high" for f in fl)
        rating = "High risk" if hi >= 2 else "Elevated risk" if hi == 1 or len(fl) >= 3 else "Low risk"
        mc, i = v["mc"], v["inputs"]
        comp.append([name, last, round(c.current_price, 2), round(c.market_cap, 2), rating, len(fl), hi,
                     round(float(bn.loc["M-score", last]), 3), int(pf.loc["F-score", last]), round(float(az.loc["Z''-score", last]), 3)])
        flags += [[name, f.key, f.title, f.severity, f.evidence] for f in fl]
        for y in c.years:
            fin.append([name, y] + [round(float(c.get(k)[y]), 2) for k in ("sales", "net_profit", "cfo", "borrowings", "receivables", "other_income", "cwip")])
            ratios += [[name, y, k, round(float(r.loc[k, y]), 4)] for k in r.index if r.loc[k, y] == r.loc[k, y] and abs(r.loc[k, y]) != float("inf")]
        scores += [[name, int(y), "Beneish M-score", round(float(m), 3)] for y, m in bn.loc["M-score"].items()]
        scores += [[name, int(y), "Piotroski F-score", int(s)] for y, s in pf.loc["F-score"].items()]
        scores += [[name, int(y), "Altman Z''-score", round(float(z), 3)] for y, z in az.loc["Z''-score"].items()]
        val.append([name, round(c.current_price, 2), round(v["base"], 2), round(mc["p10"], 2), round(mc["p50"], 2), round(mc["p90"], 2),
                    round(mc["prob_above_price"], 4), None if v["implied_growth"] is None else round(v["implied_growth"], 4),
                    round(i["wacc"], 4), round(i["ke"], 4), round(i["weight_debt"], 4), round(i["kd"], 4), round(i["terminal_g"], 4)])
        e = mc["edges"]
        dist += [[name, round(e[k], 2), round(e[k + 1], 2), round((e[k] + e[k + 1]) / 2, 2), round(n / mc["n"], 5)] for k, n in enumerate(mc["hist"])]

    _w(out / "companies.csv", ["company", "latest_fy", "price", "market_cap_cr", "forensic_rating", "flags", "high_flags", "beneish_m", "piotroski_f", "altman_z"], comp)
    _w(out / "red_flags.csv", ["company", "check", "title", "severity", "evidence"], flags)
    _w(out / "financials.csv", ["company", "fiscal_year", "sales_cr", "net_profit_cr", "operating_cash_flow_cr", "borrowings_cr", "receivables_cr", "other_income_cr", "cwip_cr"], fin)
    _w(out / "ratios.csv", ["company", "fiscal_year", "ratio", "value"], ratios)
    _w(out / "scores.csv", ["company", "fiscal_year", "score", "value"], scores)
    _w(out / "valuation.csv", ["company", "price", "base_case", "p10", "median", "p90", "prob_above_price", "implied_growth", "wacc", "cost_of_equity", "debt_weight", "cost_of_debt", "terminal_growth"], val)
    _w(out / "value_distribution.csv", ["company", "bin_low", "bin_high", "bin_mid", "share_of_runs"], dist)
    return out
