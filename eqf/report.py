"""Render the analysis as a self-contained institutional research note (inline SVG exhibits)."""
from __future__ import annotations

import html
import math
import re
from datetime import date

from . import forensics as F

HOUSE = "Paper Trail Research"
AUTHOR = "Ashaaz Jeelani"

CSS = """
:root{--ink:#111827;--ink2:#3d4554;--ink3:#6b7280;--rule:#d5d9e0;--hair:#e8ebf0;--paper:#ffffff;--bg:#eef0f3;
 --navy:#0a2240;--navy2:#123a66;--sky:#6f9fd8;--sky2:#c9dcf2;--s1:#0a2240;--s3:#6f9fd8;--grid:#edf0f4;
 --crit:#b42318;--critbg:#fdecea;--warn:#a15c00;--warnbg:#fdf3e1;--good:#11603b;--goodbg:#e7f4ec;--gold:#a8842c}
*{box-sizing:border-box;margin:0;padding:0}
html{background:var(--bg)}
body{color:var(--ink);font:13.5px/1.6 "Source Sans 3","Segoe UI",system-ui,sans-serif;-webkit-font-smoothing:antialiased;font-feature-settings:"tnum" 1,"lnum" 1}
.page{max-width:1060px;margin:28px auto;background:var(--paper);box-shadow:0 1px 2px rgba(10,34,64,.06),0 12px 40px rgba(10,34,64,.08)}
.band{background:var(--navy);color:#fff;display:flex;justify-content:space-between;align-items:center;padding:11px 44px;font-size:11px;letter-spacing:.16em;text-transform:uppercase;font-weight:600}
.band span:last-child{opacity:.75}
.band2{height:3px;background:linear-gradient(90deg,var(--gold) 0 120px,var(--sky) 120px 100%)}
.inner{padding:34px 44px 40px}
.kicker{font-size:11px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--navy2)}
h1{font:600 38px/1.08 "Source Serif 4",Georgia,serif;letter-spacing:-.015em;color:var(--navy);margin:8px 0 10px}
.thesis{font:italic 400 21px/1.35 "Source Serif 4",Georgia,serif;color:var(--ink2);max-width:780px}
.byline{display:flex;gap:18px;flex-wrap:wrap;margin-top:16px;padding-top:12px;border-top:1px solid var(--rule);font-size:12px;color:var(--ink3)}
.byline b{color:var(--ink);font-weight:600}
.lead{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:36px;margin-top:26px}
.side{border-left:1px solid var(--rule);padding-left:26px}
.box{margin-bottom:22px}
.box h4{font-size:10.5px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--navy);border-bottom:2px solid var(--navy);padding-bottom:5px;margin-bottom:8px}
.kv{display:flex;justify-content:space-between;gap:12px;padding:4px 0;border-bottom:1px solid var(--hair);font-size:12.5px}
.kv span{color:var(--ink3)} .kv b{font-weight:600}
.rating{border:1px solid var(--rule);border-left:5px solid var(--c);padding:12px 14px;margin-bottom:22px;background:linear-gradient(90deg,var(--cbg),#fff 70%)}
.rating .l{font-size:10.5px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--ink3)}
.rating .v{font:600 26px/1.15 "Source Serif 4",Georgia,serif;color:var(--c);margin-top:2px}
.rating .d{font-size:12px;color:var(--ink2);margin-top:2px}
h2{font:600 22px/1.2 "Source Serif 4",Georgia,serif;color:var(--navy);margin:38px 0 4px;display:flex;align-items:baseline;gap:12px}
h2 .n{font:700 12px "Source Sans 3",sans-serif;letter-spacing:.12em;color:var(--gold)}
.rule{height:1px;background:var(--navy);margin-bottom:14px}
h3.sub{font-size:11px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--navy);margin:0 0 8px}
.prose p{margin-bottom:11px;text-align:justify;hyphens:auto} .prose ul{margin:0 0 11px 18px} .prose li{margin-bottom:5px}
.prose .ver{font-size:11px;color:var(--ink3);border-top:1px solid var(--hair);padding-top:6px;margin-top:4px;text-align:left}
.intro{color:var(--ink2);margin-bottom:10px}
.keypts{list-style:none;margin:0!important} .keypts li{position:relative;padding:0 0 9px 18px;border-bottom:1px solid var(--hair);margin-bottom:9px}
.keypts li:before{content:"";position:absolute;left:0;top:8px;width:7px;height:7px;background:var(--gold)}
.ex{margin-bottom:24px;break-inside:avoid}
.ex .t{font-size:12.5px;font-weight:700;color:var(--navy);border-top:2px solid var(--navy);padding-top:6px}
.ex .t span{color:var(--gold);margin-right:6px}
.ex .c{font-size:11.5px;color:var(--ink3);margin-bottom:6px}
.ex .src{font-size:10.5px;color:var(--ink3);border-top:1px solid var(--hair);margin-top:6px;padding-top:4px;font-style:italic}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:28px}
.legend{display:flex;gap:16px;font-size:11px;color:var(--ink2);margin-bottom:2px} .legend i{display:inline-block;width:10px;height:10px;margin-right:6px;vertical-align:-1px}
svg text{font:10.5px "Source Sans 3","Segoe UI",sans-serif;fill:var(--ink3)} svg .lab{fill:var(--ink);font-weight:700}
table{width:100%;border-collapse:collapse;font-size:12px}
th,td{padding:5px 7px;text-align:right;border-bottom:1px solid var(--hair);white-space:nowrap} th:first-child,td:first-child{text-align:left}
thead th{font-size:10.5px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--navy);border-bottom:1.5px solid var(--navy)}
tr.tot td{border-top:1px solid var(--navy);border-bottom:none;font-weight:700}
.scroll{overflow-x:auto}
.yes{color:var(--good);font-weight:700} .no{color:#b6bcc6}
.hot{background:var(--critbg);color:var(--crit);font-weight:700}
.above{background:#eef4fb;color:var(--navy);font-weight:700}
.flag{display:grid;grid-template-columns:86px 1fr;gap:14px;padding:11px 0;border-bottom:1px solid var(--hair)}
.sev{font-size:10px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;text-align:center;padding:3px 0;height:fit-content;border:1px solid}
.sev.high{color:var(--crit);border-color:var(--crit);background:var(--critbg)} .sev.medium{color:var(--warn);border-color:var(--warn);background:var(--warnbg)}
.flag b{display:block;font-size:13.5px;color:var(--ink)} .flag p{color:var(--ink2);font-size:12.5px}
.none{padding:12px 14px;background:var(--goodbg);border-left:4px solid var(--good);color:var(--good);font-weight:600}
.stats{display:grid;grid-template-columns:repeat(4,1fr);border-top:2px solid var(--navy);border-bottom:1px solid var(--rule);margin:6px 0 20px}
.stats div{padding:10px 12px;border-right:1px solid var(--hair)} .stats div:last-child{border-right:0}
.stats span{display:block;font-size:10px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--ink3)}
.stats b{font:600 22px/1.3 "Source Serif 4",Georgia,serif;color:var(--navy)}
.disc{background:#f6f7f9;border-top:3px solid var(--navy);padding:18px 44px 22px;font-size:11px;color:var(--ink2);line-height:1.55}
.disc h4{font-size:10.5px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--navy);margin-bottom:6px}
.disc li{margin:0 0 4px 16px}
.foot{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;padding:10px 44px;font-size:10.5px;color:var(--ink3);border-top:1px solid var(--rule)}
#tip{position:fixed;pointer-events:none;background:var(--navy);color:#fff;font-size:11.5px;padding:5px 9px;opacity:0;transition:opacity .1s;z-index:9;white-space:nowrap}
.hit{fill:transparent}
@media (max-width:860px){.lead,.grid2{grid-template-columns:1fr}.side{border-left:0;padding-left:0}.inner,.band,.disc,.foot{padding-left:18px;padding-right:18px}.stats{grid-template-columns:1fr 1fr}h1{font-size:30px}}
@media print{html{background:#fff}.page{box-shadow:none;margin:0;max-width:none}.ex,.flag,table{break-inside:avoid}}
"""

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@400;600;700&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400&display=swap" rel="stylesheet">')

TIPJS = """<div id="tip"></div><script>
const tip=document.getElementById('tip');
document.addEventListener('mousemove',e=>{const t=e.target.closest('[data-tip]');if(!t){tip.style.opacity=0;return}
tip.textContent=t.dataset.tip;tip.style.opacity=1;tip.style.left=Math.min(e.clientX+12,innerWidth-tip.offsetWidth-8)+'px';tip.style.top=(e.clientY-32)+'px'});
</script>"""

esc = html.escape
SRC = f"Source: Company filings via Screener.in; {HOUSE} analysis."


def cr(v):
    return f"₹{v:,.0f} cr"


def _ticks(lo, hi, n=4):
    span = hi - lo or 1
    step = 10 ** math.floor(math.log10(span / n))
    for m in (1, 2, 2.5, 5, 10):
        if span / (step * m) <= n:
            step *= m; break
    start = math.floor(lo / step) * step
    count = min(int((hi - start) / step) + 2, 40)      # never more than 40 ticks, whatever the numbers
    return [start + i * step for i in range(count) if start + i * step <= hi + 1e-9]


def _chart_guard(fn):
    """A chart that cannot be drawn (for example every value missing) shows a note instead of stopping the report."""
    import functools
    @functools.wraps(fn)
    def wrap(*a, **k):
        try:
            return fn(*a, **k)
        except Exception:
            return '<p class="intro" style="color:var(--ink3)">Chart not available: the data for it is missing or not meaningful for this company.</p>'
    return wrap


@_chart_guard
def bars(years, series, fmt=lambda v: f"{v:,.0f}", h=220):
    W, P = 470, dict(l=48, r=6, t=8, b=24)
    vals = [v for _, _, s in series for v in s if v == v] or [0]
    lo, hi = min(0, min(vals)), max(0, max(vals))
    if hi == lo:
        hi = lo + 1                      # e.g. a debt-free company: flat zero series
    tk = _ticks(lo, hi); lo, hi = min(lo, tk[0]), max(hi, tk[-1])
    y = lambda v: P["t"] + (hi - v) / (hi - lo) * (h - P["t"] - P["b"])
    gw = (W - P["l"] - P["r"]) / len(years); bw = min(13, (gw - 8) / len(series))
    out = [f'<svg viewBox="0 0 {W} {h}" width="100%" role="img">']
    for t in tk:
        out.append(f'<line x1="{P["l"]}" x2="{W - P["r"]}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="var(--grid)"/><text x="{P["l"] - 6}" y="{y(t) + 3.5:.1f}" text-anchor="end">{fmt(t)}</text>')
    for i, yr in enumerate(years):
        x0 = P["l"] + i * gw + (gw - bw * len(series) - 2 * (len(series) - 1)) / 2
        for j, (name, col, s) in enumerate(series):
            v = s[i] if s[i] == s[i] else 0.0
            x = x0 + j * (bw + 2); top, bot = sorted((y(v), y(0)))
            out.append(f'<rect x="{x:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{max(bot - top, .5):.1f}" fill="var({col})" data-tip="FY{yr} {esc(name)}: {fmt(v)}"/>')
        out.append(f'<text x="{P["l"] + i * gw + gw / 2:.1f}" y="{h - 7}" text-anchor="middle">FY{str(yr)[2:]}</text>')
    out.append(f'<line x1="{P["l"]}" x2="{W - P["r"]}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="var(--ink)" stroke-width="1"/></svg>')
    leg = "".join(f'<span><i style="background:var({c})"></i>{esc(n)}</span>' for n, c, _ in series) if len(series) > 1 else ""
    return (f'<div class="legend">{leg}</div>' if leg else "") + "".join(out)


@_chart_guard
def line(years, vals, fmt=lambda v: f"{v:,.0f}", threshold=None, thr_label="", h=220, hot=None):
    W, P = 470, dict(l=48, r=12, t=14, b=24)
    vv = [v for v in vals if v == v] or [0]
    ext = vv + ([threshold] if threshold is not None else [])
    lo, hi = min(ext), max(ext)
    pad = (hi - lo) * .12 or max(abs(hi) * .1, 1); lo, hi = lo - pad, hi + pad
    x = lambda i: P["l"] + i * (W - P["l"] - P["r"]) / max(len(years) - 1, 1)
    y = lambda v: P["t"] + (hi - v) / (hi - lo) * (h - P["t"] - P["b"])
    out = [f'<svg viewBox="0 0 {W} {h}" width="100%" role="img">']
    for t in _ticks(lo, hi):
        if lo <= t <= hi:
            out.append(f'<line x1="{P["l"]}" x2="{W - P["r"]}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="var(--grid)"/><text x="{P["l"] - 6}" y="{y(t) + 3.5:.1f}" text-anchor="end">{fmt(t)}</text>')
    if threshold is not None:
        out.append(f'<line x1="{P["l"]}" x2="{W - P["r"]}" y1="{y(threshold):.1f}" y2="{y(threshold):.1f}" stroke="var(--crit)" stroke-dasharray="4 3"/>'
                   f'<text x="{P["l"] + 4}" y="{y(threshold) - 5:.1f}" class="lab" style="fill:var(--crit);font-weight:600">{esc(thr_label)}</text>')
    pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(vals) if v == v)
    out.append(f'<polyline points="{pts}" fill="none" stroke="var(--s1)" stroke-width="2"/>')
    for i, v in enumerate(vals):
        out.append(f'<text x="{x(i):.1f}" y="{h - 7}" text-anchor="middle">FY{str(years[i])[2:]}</text>')
        if v != v:
            continue
        isHot = hot(v) if hot else False
        out.append(f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="{4 if isHot else 3}" fill="{"var(--crit)" if isHot else "var(--s1)"}" stroke="#fff" stroke-width="1.5"/>'
                   f'<circle class="hit" cx="{x(i):.1f}" cy="{y(v):.1f}" r="12" data-tip="FY{years[i]}: {fmt(v)}"/>')
    out.append(f'<text x="{x(len(vals) - 1):.1f}" y="{y(vals[-1]) - 9:.1f}" text-anchor="end" class="lab">{fmt(vals[-1])}</text></svg>')
    return "".join(out)


@_chart_guard
def histogram(mc, price, h=230):
    W, P = 970, dict(l=16, r=16, t=30, b=30)
    hist, edges = mc["hist"], mc["edges"]
    lo, hi, top = edges[0], edges[-1], max(hist) or 1
    x = lambda v: P["l"] + (v - lo) / (hi - lo) * (W - P["l"] - P["r"])
    y = lambda c: h - P["b"] - c / top * (h - P["t"] - P["b"])
    out = [f'<svg viewBox="0 0 {W} {h}" width="100%" role="img">']
    for i, c in enumerate(hist):
        mid = (edges[i] + edges[i + 1]) / 2
        col = "var(--navy)" if mc["p10"] <= mid <= mc["p90"] else "var(--sky2)"
        out.append(f'<rect x="{x(edges[i]) + .5:.1f}" y="{y(c):.1f}" width="{max(x(edges[i + 1]) - x(edges[i]) - 1, 1):.1f}" height="{h - P["b"] - y(c):.1f}" fill="{col}" '
                   f'data-tip="₹{edges[i]:,.0f} to ₹{edges[i + 1]:,.0f}: {c / mc["n"]:.1%} of runs"/>')
    out.append(f'<line x1="{P["l"]}" x2="{W - P["r"]}" y1="{h - P["b"]}" y2="{h - P["b"]}" stroke="var(--ink)"/>')
    for v in _ticks(lo, hi, 7):
        if lo <= v <= hi:
            out.append(f'<text x="{x(v):.1f}" y="{h - 10}" text-anchor="middle">₹{v:,.0f}</text>')

    def mark(v, label, col, anchor, dash):
        if lo <= v <= hi:
            out.append(f'<line x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{P["t"] - 10}" y2="{h - P["b"]}" stroke="{col}" stroke-width="1.5" stroke-dasharray="{dash}"/>'
                       f'<text x="{x(v) + (5 if anchor == "start" else -5):.1f}" y="{P["t"] - 14}" text-anchor="{anchor}" class="lab" style="fill:{col}">{esc(label)}</text>')
        else:
            side = W - P["r"] if v > hi else P["l"]
            out.append(f'<text x="{side}" y="{P["t"] - 14}" text-anchor="{"end" if v > hi else "start"}" class="lab" style="fill:{col}">{esc(label)} {"→" if v > hi else "←"}</text>')
    mark(mc["p50"], f'Median ₹{mc["p50"]:,.0f}', "var(--gold)", "end" if price > mc["p50"] else "start", "")
    mark(price, f'Current price ₹{price:,.0f}', "var(--crit)", "start" if price > mc["p50"] else "end", "4 3")
    out.append("</svg>")
    return "".join(out)


def risk_level(flags):
    hi = sum(f.severity == "high" for f in flags)
    return ("High risk", "crit") if hi >= 2 else ("Elevated risk", "warn") if hi == 1 or len(flags) >= 3 else ("Low risk", "good")


def thesis(flags, upside, ig, prob, tg):
    level, _ = risk_level(flags)
    if level == "High risk":
        return f"Reported profits are not turning into cash: {len(flags)} red flags, and a price that assumes growth the accounts cannot support."
    qual = "The accounts hold up" if not flags else "The accounts largely hold up"
    if ig is None:
        return f"{qual}, but no plausible growth rate justifies the current price."
    if upside < -0.15:
        return f"{qual}; the price already discounts {ig:.1%} annual growth against a {tg:.0%} terminal rate."
    if upside > 0.15:
        return f"{qual}, and {prob:.0%} of simulated outcomes sit above the current price."
    return f"{qual}, and the price sits close to the middle of our simulated range."


def _md_inline(t):
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", esc(t))


def _md_block(b):
    """Minimal, escape-first markdown: bullet lists and bold, in case the model uses them."""
    lines = [l.strip() for l in b.strip().splitlines()]
    if all(l.startswith(("- ", "* ")) for l in lines):
        return "<ul>" + "".join(f"<li>{_md_inline(l[2:])}</li>" for l in lines) + "</ul>"
    return f"<p>{_md_inline(' '.join(lines))}</p>"


def _title(name):
    if not name.isupper():
        return name
    t = name.title()
    for w in ("Ltd", "Of", "And", "India"):
        t = t.replace(f" {w} ", f" {w.lower() if w in ('Of', 'And') else w} ")
    return t


def render(c, val, narrative=None) -> str:
    r, pf, bn, az, flags = F.ratios(c), F.piotroski(c), F.beneish(c), F.altman(c), F.red_flags(c)
    y, last = c.years, c.years[-1]
    mc, price, inp = val["mc"], c.current_price, val["inputs"]
    m_last, f_last, z_last = bn.loc["M-score", last], int(pf.loc["F-score", last]), az.loc["Z''-score", last]
    level, lc = risk_level(flags)
    upside = mc["p50"] / price - 1
    ig = val["implied_growth"]
    g = c.get
    counter = iter(range(1, 50))

    def ex(title, cap, body, src=SRC):
        return (f'<div class="ex"><div class="t"><span>Exhibit {next(counter)}:</span>{esc(title)}</div><div class="c">{esc(cap)}</div>'
                f'{body}<div class="src">{esc(src)}</div></div>')

    kv = lambda k, v: f'<div class="kv"><span>{k}</span><b>{v}</b></div>'
    conv5 = g("cfo")[y[-5:]].sum() / g("net_profit")[y[-5:]].sum()
    side = f"""
<div class="rating" style="--c:var(--{lc});--cbg:var(--{lc}bg)"><div class="l">Forensic rating</div><div class="v">{level}</div>
<div class="d">{len(flags)} red flag{'s' if len(flags) != 1 else ''} · {sum(f.severity == 'high' for f in flags)} high severity</div></div>
<div class="box"><h4>Key data</h4>{kv('Price', f'₹{price:,.2f}')}{kv('Market cap', cr(c.market_cap))}{kv(f'P/E (FY{str(last)[2:]})', f"{r.loc['pe', last]:.1f}x")}
{kv('ROE', f"{r.loc['roe', last]:.1%}")}{kv('ROCE', f"{r.loc['roce', last]:.1%}")}{kv('Debt / equity', f"{r.loc['debt_equity', last]:.2f}x")}{kv(f'Sales (FY{str(last)[2:]})', cr(g('sales')[last]))}</div>
<div class="box"><h4>Forensic scorecard</h4>{kv('Beneish M-score', f'<span style="color:{"var(--crit)" if m_last > -1.78 else "var(--good)"}">{m_last:.2f}</span>')}
{kv('Manipulation threshold', '−1.78')}{kv('Piotroski F-score', f'{f_last} / 9')}{kv("Altman Z''", f'{z_last:.2f}')}{kv('Cash conversion (5 yrs)', f"{conv5:.0%}")}</div>
<div class="box"><h4>Valuation</h4>{kv('Median value', f"₹{mc['p50']:,.0f}")}{kv('80% range', f"₹{mc['p10']:,.0f} – ₹{mc['p90']:,.0f}")}
{kv('Median vs price', f"{'+' if upside >= 0 else '−'}{abs(upside):.0%}")}{kv('P(value &gt; price)', f"{mc['prob_above_price']:.0%}")}{kv('Implied growth', f'{ig:.1%}' if ig is not None else '&gt; 80%')}{kv('WACC', f"{inp['wacc']:.1%}")}</div>"""

    if narrative:
        summary = "".join(_md_block(b) for b in narrative["text"].split("\n\n") if b.strip())
        summary += f'<div class="ver">Drafted by {esc(narrative["model"])} from the computed figures only. {esc(narrative["check"])}</div>'
    else:
        pts = [f"<b>Forensic rating: {level.lower()}.</b> " + (f"{len(flags)} of 15 checks fired; the most serious: {esc(flags[0].title.lower())}." if flags else "None of the 15 accounting checks fired."),
               f"<b>Beneish M-score {m_last:.2f}</b>, {'above' if m_last > -1.78 else 'below'} the −1.78 manipulation threshold; Piotroski F-score {f_last} of 9.",
               f"<b>Median simulated value ₹{mc['p50']:,.0f}</b> against a price of ₹{price:,.0f}; {mc['prob_above_price']:.0%} of 20,000 runs exceed the price.",
               (f"<b>The price implies {ig:.1%} growth</b> for ten years, fading to {inp['terminal_g']:.0%}." if ig is not None else "<b>No growth rate below 80% a year</b> justifies the price.")]
        summary = '<ul class="keypts">' + "".join(f"<li>{p}</li>" for p in pts) + "</ul>"

    profit_cash = bars(y, [("Net profit", "--s1", g("net_profit")[y].tolist()), ("Operating cash flow", "--s3", g("cfo")[y].tolist())])
    debtor = line(y, r.loc["debtor_days"][y].round(0).tolist())
    m_chart = line(bn.columns.tolist(), bn.loc["M-score"].round(2).tolist(), fmt=lambda v: f"{v:.2f}", threshold=-1.78, thr_label="Manipulation threshold −1.78", hot=lambda v: v > -1.78)
    debt_chart = bars(y, [("Borrowings", "--s1", g("borrowings")[y].tolist())])

    flag_html = "".join(f'<div class="flag"><div class="sev {f.severity}">{f.severity}</div><div><b>{esc(f.title)}</b><p>{esc(f.evidence)}</p></div></div>' for f in flags) \
        or '<div class="none">None of the fifteen accounting checks fired. The statements are internally consistent.</div>'

    def table(head, rows):
        return f'<div class="scroll"><table><thead><tr>{"".join(f"<th>{x}</th>" for x in head)}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'

    fy = lambda cols: ["FY" + str(v)[2:] for v in cols]
    pf_rows = [f"<tr><td>{esc(ix)}</td>" + "".join(f'<td class="{"yes" if v else "no"}">{"✓" if v else "–"}</td>' for v in pf.loc[ix]) + "</tr>" for ix in pf.index[:-1]]
    pf_rows.append('<tr class="tot"><td>F-score</td>' + "".join(f"<td>{int(v)}</td>" for v in pf.loc["F-score"]) + "</tr>")
    bn_rows = [f"<tr><td>{ix}</td>" + "".join(f"<td>{v:.2f}</td>" for v in bn.loc[ix]) + "</tr>" for ix in bn.index[:-1]]
    bn_rows.append('<tr class="tot"><td>M-score</td>' + "".join(f'<td class="{"hot" if v > -1.78 else ""}">{v:.2f}</td>' for v in bn.loc["M-score"]) + "</tr>")

    show = [("Sales growth", "sales_growth", "%"), ("EBITDA margin", "ebitda_margin", "%"), ("Net margin", "net_margin", "%"), ("ROE", "roe", "%"),
            ("ROCE", "roce", "%"), ("Debtor days", "debtor_days", "d"), ("Inventory days", "inventory_days", "d"), ("Debt / equity", "debt_equity", "x"),
            ("Interest cover", "interest_cover", "x"), ("Cash flow / profit", "cfo_to_profit", "x"), ("Other income / PBT", "other_income_share", "%"),
            ("Tax rate", "tax_rate", "%"), ("Free cash flow (₹ cr)", "fcf", "n"), ("P/E", "pe", "x")]
    fm = {"%": lambda v: f"{v:.1%}", "d": lambda v: f"{v:.0f}", "x": lambda v: f"{v:.1f}", "n": lambda v: f"{v:,.0f}"}
    ok = lambda v: v == v and abs(v) != float("inf")
    rt_rows = [f"<tr><td>{lab}</td>" + "".join(f"<td>{fm[k](v) if ok(v) else '–'}</td>" for v in r.loc[key, y]) + "</tr>" for lab, key, k in show]

    sens = val["sensitivity"]
    sens_rows = [f"<tr><td>{w:.1%}</td>" + "".join(f'<td class="{"above" if v > price else ""}">₹{v:,.0f}</td>' for v in row) + "</tr>" for w, row in zip(sens["wacc"], sens["grid"])]
    wacc_txt = f"{1 - inp['weight_debt']:.0%} equity at {inp['ke']:.1%}" + (f" and {inp['weight_debt']:.0%} debt at {inp['kd']:.1%} pre-tax" if inp["weight_debt"] > 0 else ", no debt")
    val_src = (f"Source: {HOUSE}. WACC {inp['wacc']:.1%} ({wacc_txt}); revenue growth {inp['growth']:.1%} (σ {inp['growth_sd']:.1%}) fading to {inp['terminal_g']:.0%}; "
               f"EBIT margin {inp['margin']:.1%} (σ {inp['margin_sd']:.1%}); return on capital {inp['roic']:.0%}; tax {inp['tax']:.0%}; net debt {cr(inp['net_debt'])}.")
    sens_head = ["WACC / g"] +[f"{t:.1%}" for t in sens["terminal_g"]]
    zone = "in the safe zone" if z_last > 5.85 else "in the grey zone" if z_last > 4.35 else "in the distress zone"

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(_title(c.name))} · {HOUSE}</title>{FONTS}<style>{CSS}</style></head><body><div class="page">
<div class="band"><span>{HOUSE} · Forensic Accounting</span><span>{date.today():%d %B %Y}</span></div><div class="band2"></div>
<div class="inner">
<div class="kicker">India · Equity Research · Company Analysis</div>
<h1>{esc(_title(c.name))}</h1>
<div class="thesis">{esc(thesis(flags, upside, ig, mc['prob_above_price'], inp['terminal_g']))}</div>
<div class="byline"><span>Analyst <b>{AUTHOR}</b></span><span>Coverage <b>FY{y[0]}–FY{last}</b></span><span>Method <b>15-check forensic screen · 20,000-path DCF</b></span></div>

<div class="lead"><div><h3 class="sub">{'Investment summary' if narrative else 'Key points'}</h3><div class="prose">{summary}</div></div><aside class="side">{side}</aside></div>

<h2><span class="n">01</span>Red flags</h2><div class="rule"></div>
<p class="intro">Fifteen checks an auditor would run on the statements, each shown with the figures that triggered it.</p>{flag_html}

<h2><span class="n">02</span>Earnings quality</h2><div class="rule"></div>
<div class="grid2">{ex('Net profit against operating cash flow', '₹ crore, fiscal years ending March', profit_cash)}
{ex('Debtor days', 'Receivables expressed as days of sales', debtor)}
{ex('Beneish M-score by year', 'Red points sit above the manipulation threshold', m_chart)}
{ex('Borrowings', '₹ crore, fiscal years ending March', debt_chart)}</div>

<h2><span class="n">03</span>Scores</h2><div class="rule"></div>
<p class="intro">Piotroski tests financial strength year on year; Beneish estimates the likelihood of earnings manipulation from eight indices. The Altman Z'' (emerging markets) score is {z_last:.2f} in FY{last}, {zone}. It measures default risk rather than earnings quality, so it can read safe while the other tests fail.</p>
{ex('Piotroski F-score components', '✓ = test passed', table(['Test'] + fy(pf.columns), pf_rows))}
{ex('Beneish M-score components', 'Index values; M-scores above −1.78 shaded', table(['Index'] + fy(bn.columns), bn_rows))}

<h2><span class="n">04</span>Valuation</h2><div class="rule"></div>
<div class="stats"><div><span>Base case</span><b>₹{val['base']:,.0f}</b></div><div><span>Median, 20,000 runs</span><b>₹{mc['p50']:,.0f}</b></div>
<div><span>P(value &gt; price)</span><b>{mc['prob_above_price']:.0%}</b></div><div><span>Implied growth</span><b>{f'{ig:.1%}' if ig is not None else '&gt; 80%'}</b></div></div>
{ex('Distribution of value per share across 20,000 simulations', f"Navy bars mark the central 80% of outcomes (₹{mc['p10']:,.0f} to ₹{mc['p90']:,.0f})", histogram(mc, price), val_src)}
{ex('Base-case value per share: sensitivity to WACC and terminal growth', 'Shaded cells exceed the current price', table(sens_head, sens_rows))}

<h2><span class="n">05</span>Financial summary</h2><div class="rule"></div>
{ex('Ten-year ratio history', 'Fiscal years ending March', table(['Ratio'] + fy(y), rt_rows))}
</div>
<div class="disc"><h4>Methodology and disclosures</h4><ul>{''.join(f'<li>{esc(l)}</li>' for l in F.LIMITATIONS + c.notes)}
<li>Valuation margins exclude other income; cash and investments are added back through net debt.</li>
<li>This report was generated automatically from public financial statements as an analytical exercise. It is not investment advice or a recommendation to buy or sell any security.</li></ul></div>
<div class="foot"><span>{HOUSE} · prepared by {AUTHOR}</span><span>Source file: {esc(c.source.replace(chr(92), '/').split('/')[-1])}</span></div>
</div>{TIPJS}</body></html>"""
