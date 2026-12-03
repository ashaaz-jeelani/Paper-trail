"""Read the 'Data Sheet' tab of a Screener.in 'Export to Excel' workbook.

The sheet is a vertical stack of blocks (META, PROFIT & LOSS, Quarters, BALANCE SHEET,
CASH FLOW, PRICE, DERIVED). Each block has a 'Report Date' row followed by line items
with one column per year. Parsing is by label, not by fixed row number, so small layout
changes between Screener versions do not break it. All money values are Rs crore.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

import pandas as pd
from openpyxl import load_workbook

SECTIONS = {"PROFIT & LOSS": "pl", "QUARTERS": "qtr", "BALANCE SHEET": "bs", "CASH FLOW": "cf",
            "CASH FLOW:": "cf", "DERIVED:": "derived", "PRICE:": "price"}

# canonical names used by the rest of the engine -> labels Screener uses
ALIASES = {
    "sales": ["Sales", "Revenue", "Sales+"],
    "raw_material": ["Raw Material Cost"],
    "change_in_inventory": ["Change in Inventory"],
    "power_fuel": ["Power and Fuel"],
    "other_mfr": ["Other Mfr. Exp", "Other Mfr Exp"],
    "employee": ["Employee Cost"],
    "selling_admin": ["Selling and admin", "Selling and Admin"],
    "other_expenses": ["Other Expenses"],
    "other_income": ["Other Income"],
    "depreciation": ["Depreciation"],
    "interest": ["Interest"],
    "pbt": ["Profit before tax"],
    "tax": ["Tax"],
    "net_profit": ["Net profit", "Net Profit"],
    "dividend": ["Dividend Amount"],
    "equity_capital": ["Equity Share Capital"],
    "reserves": ["Reserves"],
    "borrowings": ["Borrowings"],
    "other_liabilities": ["Other Liabilities"],
    "total": ["Total"],
    "net_block": ["Net Block"],
    "cwip": ["Capital Work in Progress"],
    "investments": ["Investments"],
    "other_assets": ["Other Assets"],
    "receivables": ["Receivables"],
    "inventory": ["Inventory"],
    "cash": ["Cash & Bank", "Cash and Bank"],
    "shares": ["No. of Equity Shares"],
    "face_value": ["Face value", "Face Value"],
    "cfo": ["Cash from Operating Activity"],
    "cfi": ["Cash from Investing Activity"],
    "cff": ["Cash from Financing Activity"],
    "net_cash_flow": ["Net Cash Flow"],
    "adj_shares_cr": ["Adjusted Equity Shares in Cr"],
}
LABEL_TO_KEY = {lab.strip().lower(): k for k, labs in ALIASES.items() for lab in labs}


@dataclass
class Company:
    name: str
    years: list[int]
    pl: pd.DataFrame          # rows = canonical items, columns = fiscal year (e.g. 2024 = FY ending Mar-2024)
    bs: pd.DataFrame
    cf: pd.DataFrame
    price: pd.Series          # share price at each year end
    current_price: float
    market_cap: float         # Rs crore
    shares_cr: pd.Series      # adjusted shares outstanding, crore
    source: str = ""
    notes: list[str] = field(default_factory=list)

    def get(self, item: str) -> pd.Series:
        for df in (self.pl, self.bs, self.cf):
            if item in df.index:
                return df.loc[item].astype(float)
        if item == "shares_cr":
            return self.shares_cr
        raise KeyError(item)


def _year(v) -> int | None:
    if isinstance(v, (datetime, date)):
        return v.year
    if isinstance(v, str):
        for fmt in ("%b-%y", "%b %Y", "%Y-%m-%d", "%d-%m-%Y"):
            try:
                return datetime.strptime(v.strip(), fmt).year
            except ValueError:
                pass
    return None


def _num(v) -> float:
    if v is None or v == "":
        return 0.0
    try:
        return float(v)
    except (TypeError, ValueError):
        return float("nan")


def load(path: str) -> Company:
    wb = load_workbook(path, data_only=True, read_only=True)
    ws = wb["Data Sheet"] if "Data Sheet" in wb.sheetnames else wb[wb.sheetnames[0]]
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    wb.close()            # read-only workbooks keep the file locked on Windows until closed

    name, meta = "Unknown company", {}
    blocks: dict[str, dict] = {}
    section, dates = None, []
    for r in rows:
        if not r or r[0] is None:
            continue
        label = str(r[0]).strip()
        key_upper = label.upper()
        if key_upper == "COMPANY NAME":
            name = str(r[1]).strip()
            continue
        if key_upper in SECTIONS:
            section = SECTIONS[key_upper]
            blocks.setdefault(section, {})
            if section == "price":       # PRICE: row carries the values itself
                blocks["price"]["price"] = r[1:]
            continue
        if key_upper == "META":
            section = "meta"
            continue
        if section == "meta":
            meta[label.lower()] = r[1]
            continue
        if label.lower() == "report date":
            dates = [_year(v) for v in r[1:]]
            blocks.setdefault(section, {})["_dates"] = dates
            continue
        k = LABEL_TO_KEY.get(label.lower())
        if section and k:
            blocks[section][k] = r[1:]

    def frame(sec: str) -> pd.DataFrame:
        b = blocks.get(sec, {})
        ds = b.get("_dates") or dates
        cols = [(i, y) for i, y in enumerate(ds) if y]
        data = {k: [_num(v[i]) if i < len(v) else float("nan") for i, _ in cols] for k, v in b.items() if k != "_dates"}
        return pd.DataFrame(data, index=[y for _, y in cols]).T

    pl, bs, cf = frame("pl"), frame("bs"), frame("cf")
    years = sorted(set(pl.columns) & set(bs.columns) & set(cf.columns))
    pl, bs, cf = pl[years], bs[years], cf[years]

    pdates = blocks.get("pl", {}).get("_dates", [])
    praw = blocks.get("price", {}).get("price", [])
    price = pd.Series({y: (_num(praw[i]) if praw[i] not in (None, "") else float("nan")) for i, y in enumerate(pdates) if y and i < len(praw)}).reindex(years)

    der = blocks.get("derived", {})
    if "adj_shares_cr" in der:
        shares = pd.Series({y: _num(der["adj_shares_cr"][i]) for i, y in enumerate(pdates) if y and i < len(der["adj_shares_cr"])}).reindex(years)
    else:
        shares = bs.loc["shares"] / 1e7 if "shares" in bs.index else pd.Series(float("nan"), index=years)

    cp = _num(meta.get("current price"))
    mc = _num(meta.get("market capitalization"))
    notes = []
    if not cp or cp != cp:
        cp = float(price.dropna().iloc[-1]); notes.append("Current price missing; used last year-end price.")
    if not mc or mc != mc:
        mc = cp * float(shares.iloc[-1]); notes.append("Market cap missing; computed from price and shares.")
    return Company(name, years, pl, bs, cf, price, cp, mc, shares, source=str(path), notes=notes)
