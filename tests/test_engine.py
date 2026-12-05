import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eqf import forensics as F, valuation as V, narrative as N  # noqa: E402
from eqf.screener import load  # noqa: E402

SAMPLES = ROOT / "samples"


@pytest.fixture(scope="session", autouse=True)
def samples():
    if not (SAMPLES / "mirage.xlsx").exists():
        subprocess.run([sys.executable, str(SAMPLES / "make_samples.py")], check=True)


@pytest.fixture(scope="session")
def key():
    return json.loads((SAMPLES / "answer_key.json").read_text())


@pytest.fixture(scope="session", params=["northwind", "mirage"])
def company(request):
    return load(SAMPLES / f"{request.param}.xlsx")


def test_parser_reads_ten_years_and_balance_sheet_balances(company):
    assert len(company.years) == 10
    g = company.get
    assets = g("net_block") + g("cwip") + g("investments") + g("other_assets")
    liabs = g("equity_capital") + g("reserves") + g("borrowings") + g("other_liabilities")
    assert ((assets - liabs).abs() < 1).all()


def test_cash_flow_ties_to_change_in_cash(company):
    g = company.get
    net = g("cfo") + g("cfi") + g("cff")
    assert ((net - g("net_cash_flow")).abs() < 1).all()
    assert ((g("cash").diff().dropna() - net.iloc[1:]).abs() < 1).all()


def test_every_planted_flag_found_and_no_false_alarms(company, key):
    got = {f.key for f in F.red_flags(company)}
    assert got == set(key[company.name]["flags"])


def test_beneish_fires_exactly_in_manipulation_years(company, key):
    m = F.beneish(company).loc["M-score"]
    assert sorted(int(y) for y in m[m > -1.78].index) == key[company.name]["beneish_manipulator_years"]


def test_piotroski_total_is_sum_of_tests(company):
    pf = F.piotroski(company)
    assert (pf.iloc[:-1].sum() == pf.loc["F-score"]).all()
    assert pf.loc["F-score"].between(0, 9).all()


def test_share_issue_years_fail_piotroski_dilution_test():
    c = load(SAMPLES / "mirage.xlsx")
    row = F.piotroski(c).loc["No new shares issued"]
    assert row[2022] == 0 and row[2024] == 0 and row[2025] == 0 and row[2023] == 1


def test_value_falls_as_discount_rate_rises():
    i = V.calibrate(load(SAMPLES / "northwind.xlsx"))
    grid, waccs, _ = V.sensitivity(i)
    col = [row[2] for row in grid]
    assert all(a > b for a, b in zip(col, col[1:]))


def test_reverse_dcf_reproduces_price():
    i = V.calibrate(load(SAMPLES / "northwind.xlsx"))
    g = V.implied_growth(i)
    from dataclasses import asdict
    assert abs(V.base_case(V.Inputs(**{**asdict(i), "growth": g})) - i.price) / i.price < 1e-4


def test_monte_carlo_median_near_base_case():
    r = V.run(load(SAMPLES / "northwind.xlsx"))
    assert abs(r["mc"]["p50"] / r["base"] - 1) < 0.10
    assert r["mc"]["p10"] < r["mc"]["p50"] < r["mc"]["p90"]


def test_mirage_price_needs_implausible_growth():
    g = V.implied_growth(V.calibrate(load(SAMPLES / "mirage.xlsx")))
    assert g is None or g > 0.5


def test_wacc_uses_company_debt():
    i = V.calibrate(load(SAMPLES / "mirage.xlsx"), ke=0.12)
    assert 0 < i.weight_debt < 1 and abs(i.wacc - ((1 - i.weight_debt) * 0.12 + i.weight_debt * i.kd * (1 - i.tax))) < 1e-9


def test_narrative_checker_catches_invented_figures():
    c = load(SAMPLES / "mirage.xlsx")
    fct = N.facts(c, V.run(c))
    p = fct["net_profit_rs_cr"]["last"]
    traced = f"Net profit reached ₹{p:,.0f} crore in FY2025 and the M-score of {fct['beneish_m_score_by_year']['2025']} is above -1.78."
    assert N.verify(traced, fct, c.years) == []
    assert set(N.verify("Profit grew 47% and the shares trade at ₹6,200.", fct, c.years)) == {"47", "6,200"}
    # fiscal-year labels are not figures: "FY2025" must not be read as "025"
    assert N.verify("It was −1.04 in FY2025 and the threshold is −1.78.", fct, c.years) == []


def test_beneish_history_flag_only_when_latest_is_clean():
    for name in ("mirage", "northwind"):
        keys = {f.key for f in F.red_flags(load(SAMPLES / f"{name}.xlsx"))}
        assert "beneish_history" not in keys


def test_operating_companies_are_not_treated_as_banks():
    from eqf.pipeline import is_financial
    for f in ("samples/mirage.xlsx", "samples/northwind.xlsx"):
        assert not is_financial(load(f))
