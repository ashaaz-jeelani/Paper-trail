"""Generate two fictional companies in the exact layout of a Screener.in 'Export to Excel' file.

Northwind Industries: a clean, steadily growing manufacturer.
Mirage Textiles:      clean for five years, then from FY2021 it books revenue it never collects,
                      capitalises costs, borrows to fund the gap and dresses up profit.
Every statement is built from flows, so each balance sheet balances and each cash flow ties.
The red flags planted in Mirage are written to answer_key.json; the tests check the engine
finds all of them and raises none on Northwind.
"""
import json
from datetime import date
from pathlib import Path

from openpyxl import Workbook

OUT = Path(__file__).parent
YEARS = list(range(2016, 2026))


def build(p):
    n = len(YEARS)
    s = {k: [0.0] * n for k in ["sales", "rm", "chg_inv", "power", "omfr", "emp", "sga", "oexp", "oi", "dep", "int", "pbt", "tax", "np", "div",
                                 "eq", "res", "borr", "ol", "nb", "cwip", "invest", "oa", "rec", "inv", "cash", "shares",
                                 "cfo", "cfi", "cff", "ncf", "price"]}
    sales, nb, cwip, borr, cash, res = p["sales0"], p["nb0"], p["cwip0"][0], p["borr"][0], p["cash0"], p["res0"]
    shares, soft, invest = p["shares0"], p["soft"][0], p["invest0"]
    rec_prev = p["dso"][0] / 365 * sales / (1 + p["g"][0])
    inv_prev = p["dio"] / 365 * sales * p["rm"] / (1 + p["g"][0])
    ol_prev = p["dpo"] / 365 * sales * p["rm"] / (1 + p["g"][0])
    borr_prev, cwip_prev, soft_prev, nb_prev = borr, cwip, soft, nb
    for t, y in enumerate(YEARS):
        sales = sales * (1 + p["g"][t])
        rm = p["rm"] * sales
        inv = p["dio"] / 365 * rm
        chg_inv = inv - inv_prev
        power, omfr = 0.06 * sales, 0.04 * sales
        emp, sga, oexp = p["emp"] * sales, p["sga"] * sales, 0.03 * sales
        ebitda = sales - (rm - chg_inv) - power - omfr - emp - sga - oexp
        dep = p["dep_rate"] * nb_prev
        borr = p["borr"][t]
        interest = p["int_rate"] * (borr + borr_prev) / 2
        oi = p["oi"][t] * max(ebitda, 1)
        pbt = ebitda + oi - dep - interest
        tax = p["tax"][t] * pbt
        np_ = pbt - tax
        div = p["payout"] * np_
        new_shares = p["issue"][t]                         # crore shares issued this year
        raise_amt = new_shares * p["issue_price"]
        shares += new_shares
        rec = p["dso"][t] / 365 * sales
        ol = p["dpo"] / 365 * rm
        cwip = p["cwip0"][t]
        soft = p["soft"][t]
        capex_cap = p["capex"] * sales                      # capitalised into net block
        nb = nb_prev + capex_cap - dep
        d_invest = p["d_invest"][t]
        invest += d_invest
        cfo = np_ + dep - (rec - rec_prev) - (inv - inv_prev) + (ol - ol_prev) - (soft - soft_prev)
        cfi = -(capex_cap + (cwip - cwip_prev) + d_invest)
        cff = (borr - borr_prev) + raise_amt - div
        ncf = cfo + cfi + cff
        cash = cash + ncf
        res = res + np_ - div + raise_amt - new_shares * 10 * 1e7 / 1e7   # premium to reserves; FV Rs 10
        eq = shares * 10                                      # crore shares x Rs10 = Rs crore
        oa = rec + inv + cash + soft
        total_a = nb + cwip + invest + oa
        res = total_a - eq - borr - ol if t == 0 else res     # opening plug only in first year
        eps = np_ / shares
        price = max(eps * p["pe"][t], 1)
        for k, v in dict(sales=sales, rm=rm, chg_inv=chg_inv, power=power, omfr=omfr, emp=emp, sga=sga, oexp=oexp, oi=oi, dep=dep,
                         int=interest, pbt=pbt, tax=tax, np=np_, div=div, eq=eq, res=res, borr=borr, ol=ol, nb=nb, cwip=cwip,
                         invest=invest, oa=oa, rec=rec, inv=inv, cash=cash, shares=shares, cfo=cfo, cfi=cfi, cff=cff, ncf=ncf, price=price).items():
            s[k][t] = round(v, 2)
        rec_prev, inv_prev, ol_prev, borr_prev, cwip_prev, soft_prev, nb_prev = rec, inv, ol, borr, cwip, soft, nb
    # integrity: assets = liabilities every year
    for t in range(n):
        a = s["nb"][t] + s["cwip"][t] + s["invest"][t] + s["oa"][t]
        l = s["eq"][t] + s["res"][t] + s["borr"][t] + s["ol"][t]
        assert abs(a - l) < 0.5, (p["name"], YEARS[t], a, l)
    return s


def write(p, s, path):
    wb = Workbook(); ws = wb.active; ws.title = "Data Sheet"
    dts = [date(y, 3, 31) for y in YEARS]
    last = len(YEARS) - 1
    R = lambda *v: ws.append(list(v))
    R("COMPANY NAME", p["name"]); R(); R("LATEST VERSION", 1); R()
    R("META"); R("Number of shares", s["shares"][last] * 1e7); R("Face Value", 10)
    R("Current Price", p["current_price"]); R("Market Capitalization", round(p["current_price"] * s["shares"][last], 2)); R()
    R("PROFIT & LOSS"); R("Report Date", *dts)
    for lab, k in [("Sales", "sales"), ("Raw Material Cost", "rm"), ("Change in Inventory", "chg_inv"), ("Power and Fuel", "power"),
                   ("Other Mfr. Exp", "omfr"), ("Employee Cost", "emp"), ("Selling and admin", "sga"), ("Other Expenses", "oexp"),
                   ("Other Income", "oi"), ("Depreciation", "dep"), ("Interest", "int"), ("Profit before tax", "pbt"), ("Tax", "tax"),
                   ("Net profit", "np"), ("Dividend Amount", "div")]:
        R(lab, *s[k])
    R(); R("BALANCE SHEET"); R("Report Date", *dts)
    for lab, k in [("Equity Share Capital", "eq"), ("Reserves", "res"), ("Borrowings", "borr"), ("Other Liabilities", "ol")]:
        R(lab, *s[k])
    R("Total", *[round(s["eq"][i] + s["res"][i] + s["borr"][i] + s["ol"][i], 2) for i in range(len(YEARS))])
    for lab, k in [("Net Block", "nb"), ("Capital Work in Progress", "cwip"), ("Investments", "invest"), ("Other Assets", "oa")]:
        R(lab, *s[k])
    R("Total", *[round(s["nb"][i] + s["cwip"][i] + s["invest"][i] + s["oa"][i], 2) for i in range(len(YEARS))])
    for lab, k in [("Receivables", "rec"), ("Inventory", "inv"), ("Cash & Bank", "cash")]:
        R(lab, *s[k])
    R("No. of Equity Shares", *[round(v * 1e7) for v in s["shares"]]); R("New Bonus Shares", *[0] * len(YEARS)); R("Face value", *[10] * len(YEARS))
    R(); R("CASH FLOW:"); R("Report Date", *dts)
    for lab, k in [("Cash from Operating Activity", "cfo"), ("Cash from Investing Activity", "cfi"), ("Cash from Financing Activity", "cff"), ("Net Cash Flow", "ncf")]:
        R(lab, *s[k])
    R(); R("PRICE:", *s["price"]); R(); R("DERIVED:"); R("Adjusted Equity Shares in Cr", *s["shares"])
    wb.save(path)


N = len(YEARS)
northwind = dict(name="Northwind Industries Ltd (fictional)", sales0=1800, g=[.11, .12, .10, .13, .04, .14, .12, .11, .12, .10],
    rm=.48, dio=55, dso=[58] * N, dpo=60, emp=.09, sga=.07, oi=[.04] * N, dep_rate=.08, int_rate=.09,
    borr=[300, 290, 280, 260, 270, 250, 240, 230, 220, 210], tax=[.25] * N, payout=.30, issue=[0] * N, issue_price=0,
    capex=.06, cwip0=[60, 70, 65, 80, 75, 85, 90, 95, 100, 110], soft=[120] * N, d_invest=[10] * N, invest0=150,
    nb0=1100, cash0=90, res0=0, shares0=12.0, pe=[18, 19, 21, 20, 17, 22, 21, 19, 18, 17], current_price=0)

mir_g = [.09, .10, .08, .11, .05, .24, .28, .31, .27, .30]
mirage = dict(name="Mirage Textiles Ltd (fictional)", sales0=1500, g=mir_g,
    rm=.50, dio=60, dso=[62, 60, 63, 61, 64, 105, 150, 195, 240, 285], dpo=55, emp=.08, sga=.07,
    oi=[.04, .04, .05, .04, .05, .14, .22, .29, .34, .38], dep_rate=.08, int_rate=.105,
    borr=[400, 390, 380, 390, 400, 620, 1000, 1500, 2000, 2700], tax=[.25, .25, .25, .26, .25, .17, .12, .09, .08, .07], payout=.25,
    issue=[0, 0, 0, 0, 0, 0, 1.5, 0, 2.0, 2.5], issue_price=180, capex=.04,
    cwip0=[50, 55, 60, 52, 58, 210, 390, 560, 720, 905], soft=[100, 100, 100, 100, 100, 200, 360, 560, 800, 1100],
    d_invest=[5, 5, 5, 5, 5, 40, 60, 80, 90, 120], invest0=80,
    nb0=950, cash0=70, res0=0, shares0=10.0, pe=[14, 15, 14, 15, 13, 22, 28, 34, 36, 38], current_price=0)

answer_key = {
    "Northwind Industries Ltd (fictional)": {"flags": [], "beneish_manipulator_years": []},
    "Mirage Textiles Ltd (fictional)": {
        "flags": ["cash_conversion", "receivable_days", "other_income", "cwip_buildup", "debt_outpacing_sales",
                  "low_tax_rate", "equity_dilution", "dividend_without_cash", "profit_cash_divergence", "beneish", "soft_assets"],
        "beneish_manipulator_years": [2021, 2022, 2023, 2024, 2025]},
}

if __name__ == "__main__":
    for p, fn in [(northwind, "northwind.xlsx"), (mirage, "mirage.xlsx")]:
        s = build(p)
        p["current_price"] = round(s["price"][-1] * 1.04, 2)
        write(p, s, OUT / fn)
        print("wrote", fn)
    (OUT / "answer_key.json").write_text(json.dumps(answer_key, indent=2))
    print("wrote answer_key.json")
