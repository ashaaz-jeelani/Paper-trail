"""python -m eqf path/to/screener_export.xlsx [more.xlsx ...] [--out reports] [--narrative] [--ke 0.12] [--tg 0.05] [--wacc 0.10]
python -m eqf app        starts the Paper Trail web interface"""
import argparse
import glob
import sys

from .pipeline import analyse, export_powerbi


def main():
    from .app import load_local_key
    load_local_key()          # ANTHROPIC_API_KEY, or settings.local.json (git-ignored)
    if len(sys.argv) > 1 and sys.argv[1] == "desktop":
        from .app import desktop
        desktop()
        return
    if len(sys.argv) > 1 and sys.argv[1] == "app":
        from .app import serve
        serve(open_browser="--no-browser" not in sys.argv)
        return
    ap = argparse.ArgumentParser(prog="eqf", description="Forensic equity analysis from a Screener.in Excel export.")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", default="reports")
    ap.add_argument("--ke", type=float, default=0.12, help="cost of equity; WACC is built from this and the company's own debt")
    ap.add_argument("--wacc", type=float, default=None, help="override the computed WACC")
    ap.add_argument("--tg", type=float, default=0.05, help="terminal growth")
    ap.add_argument("--narrative", action="store_true", help="add a Claude-written summary (needs ANTHROPIC_API_KEY)")
    ap.add_argument("--powerbi", default="powerbi", help="folder for the Power BI CSV tables ('' to skip)")
    a = ap.parse_args()
    files = [m for pat in a.files for m in (sorted(glob.glob(pat)) or [pat])]   # Windows shells do not expand *.xlsx
    results = []
    for f in files:
        r = analyse(f, a.out, ke=a.ke, tg=a.tg, wacc=a.wacc, narrative=a.narrative)
        results.append(r)
        print(f"{r['company']}: {r['flags']} flags, M {r['beneish']:.2f}, F {r['piotroski']}, "
              f"median value Rs {r['median']:,.0f} vs price Rs {r['price']:,.0f} -> {a.out}\\{r['html']}")
    if a.powerbi and results:
        print(f"Power BI tables for {len(results)} companies -> {export_powerbi(results, a.powerbi)}")


if __name__ == "__main__":
    main()
