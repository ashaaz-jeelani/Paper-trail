"""Claude-written analyst summary, with every figure checked against the computed data.

Claude receives only the facts this engine computed (as JSON) and is told to use no other
numbers. After it answers, every number in the text is extracted and matched against the
facts. If any figure cannot be traced, Claude gets one retry with the offending figures
listed; if it still fails, the report says so instead of hiding it.
"""
from __future__ import annotations

import json
import re

import anthropic

from . import forensics as F
from .screener import Company

MODEL = "claude-opus-5-5"

SYSTEM = """You are an equity research analyst with a chartered accountant's eye for accounting quality.
Write a summary of the company for an investment committee, in three or four short paragraphs of plain prose.
Paragraph one gives the verdict: how much the reported numbers can be trusted and what the valuation says.
The middle paragraphs explain the most important red flags (or the absence of them) and how they connect.
The last paragraph covers valuation: the simulated value range against the price, and what growth the price implies.
Rules:
- Use only figures that appear in the JSON facts you are given, written the same way or rounded from them. Do not compute new numbers and do not bring in outside knowledge about the company.
- Indian conventions: rupees as ₹ and amounts in crore.
- Write paragraphs only: no headings, lists, bullet points, bold or other markdown, no em dashes and no exclamation marks.
- Do not give a buy or sell recommendation."""


def facts(c: Company, val: dict) -> dict:
    r, pf, bn, az = F.ratios(c), F.piotroski(c), F.beneish(c), F.altman(c)
    y0, y1 = c.years[0], c.years[-1]
    mc = val["mc"]
    f = lambda v, d=1: round(float(v), d)
    return {
        "company": c.name, "period": f"FY{y0} to FY{y1}", "price_rs": f(c.current_price, 0), "market_cap_rs_cr": f(c.market_cap, 0),
        "sales_rs_cr": {"first": f(c.get("sales")[y0], 0), "last": f(c.get("sales")[y1], 0)},
        "net_profit_rs_cr": {"first": f(c.get("net_profit")[y0], 0), "last": f(c.get("net_profit")[y1], 0)},
        "operating_cash_flow_rs_cr": {"first": f(c.get("cfo")[y0], 0), "last": f(c.get("cfo")[y1], 0)},
        "pe_latest": f(r.loc["pe", y1]), "roe_latest_pct": f(r.loc["roe", y1] * 100), "debt_equity_latest": f(r.loc["debt_equity", y1], 2),
        "piotroski_f_score_latest": int(pf.loc["F-score", y1]), "piotroski_scale": "0 to 9",
        "beneish_m_score_by_year": {str(k): f(v, 2) for k, v in bn.loc["M-score"].items()}, "beneish_threshold": -1.78,
        "altman_z_latest": f(az.loc["Z''-score", y1], 2), "altman_zones": "safe above 5.85, distress below 4.35",
        "red_flags": [{"title": x.title, "severity": x.severity, "evidence": x.evidence} for x in F.red_flags(c)],
        "valuation": {"simulations": mc["n"], "p10_rs": f(mc["p10"], 0), "median_rs": f(mc["p50"], 0), "p90_rs": f(mc["p90"], 0),
                      "prob_value_above_price_pct": f(mc["prob_above_price"] * 100, 0), "base_case_rs": f(val["base"], 0),
                      "wacc_pct": f(val["inputs"]["wacc"] * 100), "cost_of_equity_pct": f(val["inputs"]["ke"] * 100),
                      "debt_weight_pct": f(val["inputs"]["weight_debt"] * 100, 0), "pre_tax_cost_of_debt_pct": f(val["inputs"]["kd"] * 100), "terminal_growth_pct": f(val["inputs"]["terminal_g"] * 100),
                      "implied_growth_pct": None if val["implied_growth"] is None else f(val["implied_growth"] * 100),
                      "implied_growth_note": "no growth rate below 80% a year justifies the price" if val["implied_growth"] is None else ""},
    }


NUM = re.compile(r"(?<![A-Za-z0-9.])[-−]?\d[\d,]*(?:\.\d+)?")


def _nums(text: str) -> list[float]:
    out = []
    for m in NUM.findall(text):
        s = m.replace(",", "").replace("−", "-")
        try:
            out.append(float(s))
        except ValueError:
            pass
    return out


def verify(text: str, fct: dict, years: list[int]) -> list[str]:
    """Return figures in `text` that cannot be traced to `fct`."""
    known = set()
    for v in _nums(json.dumps(fct, ensure_ascii=False)):
        known.update({v, abs(v)})
    ok = lambda x: (x in known or any(abs(x - k) <= max(0.051, abs(k) * 0.006) for k in known)
                    or (years[0] - 1 <= x <= years[-1] + 1) or (x.is_integer() and 0 <= x <= 10))
    bad = []
    for m in NUM.finditer(text):
        raw = m.group()
        x = float(raw.replace(",", "").replace("−", "-"))
        if not (ok(x) or ok(abs(x))):
            bad.append(raw)
    return bad


def _ask(client, content: str) -> str:
    resp = client.beta.messages.create(
        model=MODEL, max_tokens=16000, system=SYSTEM,
        output_config={"effort": "medium"},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        messages=[{"role": "user", "content": content}],
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude declined to write the summary.")
    return "".join(b.text for b in resp.content if b.type == "text").strip()


def write(c: Company, val: dict) -> dict | None:
    fct = facts(c, val)
    try:
        client = anthropic.Anthropic()
        prompt = "Facts (JSON):\n" + json.dumps(fct, ensure_ascii=False, indent=1)
        text = _ask(client, prompt)
        bad = verify(text, fct, c.years)
        if bad:
            text = _ask(client, prompt + "\n\nA previous draft used figures that are not in the facts: " + ", ".join(bad)
                        + ". Rewrite it using only figures from the facts.")
            bad = verify(text, fct, c.years)
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
        print(f"  narrative skipped: credentials problem ({e.__class__.__name__})"); return None
    except (anthropic.RateLimitError, anthropic.APIStatusError, anthropic.APIConnectionError, RuntimeError) as e:
        print(f"  narrative skipped: {e}"); return None
    n = len(NUM.findall(text))
    check = (f"All {n} figures in this summary were checked against the computed data." if not bad
             else f"Warning: {len(bad)} figure(s) could not be traced to the data: {', '.join(bad)}.")
    return {"text": text, "model": MODEL, "check": check, "unverified": bad}
