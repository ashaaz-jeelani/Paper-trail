"""One function that runs the whole engine on one file. Used by the command line and the web app."""
from __future__ import annotations

import json
from pathlib import Path

from . import forensics, powerbi, report, valuation
from .screener import load


class UnsupportedCompany(ValueError):
    """Raised for businesses the industrial model does not fit (banks, NBFCs)."""


def is_financial(c) -> bool:
    """Banks and NBFCs: no receivables or inventory, and balance sheets funded several times over by
    deposits and borrowings. The forensic checks and the DCF assume an operating company, so they do not apply."""
    import re
    if re.search(r"\bBANK\b", c.name.upper()):
        return True
    y3 = c.years[-3:]
    try:
        no_wc = float(c.get("receivables")[y3].abs().sum()) == 0 and float(c.get("inventory")[y3].abs().sum()) == 0
        last = c.years[-1]
        equity = float(c.get("equity_capital")[last] + c.get("reserves")[last])
        levered = equity > 0 and float(c.get("borrowings")[last]) > 3 * equity
    except KeyError:
        return False
    return no_wc and levered


def analyse(path, out="reports", ke=0.12, tg=0.05, wacc=None, narrative=False, on_stage=lambda s: None) -> dict:
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    on_stage("parse")
    c = load(path)
    if is_financial(c):
        raise UnsupportedCompany(f"{c.name} is a bank or NBFC. Paper Trail's checks and valuation are built for operating "
                                 "companies (manufacturing, IT, retail, services), so it does not analyse lenders yet.")
    on_stage("screen")
    s = forensics.summary(c)
    on_stage("value")
    val = valuation.run(c, ke=ke, terminal_g=tg, wacc=wacc)
    narr = None
    if narrative:
        on_stage("explain")
        from . import narrative as N
        narr = N.write(c, val)
    on_stage("report")
    stem = Path(path).stem
    html_path, json_path = out / f"{stem}.html", out / f"{stem}.json"
    html_path.write_text(report.render(c, val, narr), encoding="utf-8")
    json_path.write_text(json.dumps({"company": c.name, **s, "valuation": {k: v for k, v in val.items() if k != "mc"},
                                     "mc": {k: v for k, v in val["mc"].items() if k not in ("hist", "edges")}}, indent=2, default=float))
    hi = sum(f["severity"] == "high" for f in s["flags"])
    return {"company": c.name, "stem": stem, "years": [c.years[0], c.years[-1]], "price": c.current_price,
            "rating": "High risk" if hi >= 2 else "Elevated risk" if hi == 1 or len(s["flags"]) >= 3 else "Low risk",
            "flags": len(s["flags"]), "high_flags": hi, "beneish": s["beneish"], "piotroski": s["piotroski"], "altman": s["altman"],
            "median": val["mc"]["p50"], "p10": val["mc"]["p10"], "p90": val["mc"]["p90"], "prob_above_price": val["mc"]["prob_above_price"],
            "implied_growth": val["implied_growth"], "wacc": val["inputs"]["wacc"],
            "narrative": None if not narr else {"check": narr["check"], "unverified": narr["unverified"]},
            "html": html_path.name, "json": json_path.name, "_company": c, "_val": val}


def export_powerbi(results, folder="powerbi"):
    return powerbi.export([(r["_company"], r["_val"]) for r in results], folder)
