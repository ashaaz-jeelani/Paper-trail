"""Runs one analysis in a separate process, so the app can stop it if it ever takes too long."""
from __future__ import annotations

import traceback


def run(path, params, q):
    try:
        from .pipeline import analyse
        r = analyse(path, params["reports"], ke=params["ke"], tg=params["tg"], narrative=params["narrative"],
                    on_stage=lambda s: q.put(("stage", s)))
        q.put(("done", r))
    except Exception as e:
        from .pipeline import UnsupportedCompany
        q.put(("error", str(e) if isinstance(e, UnsupportedCompany) else f"{type(e).__name__}: {e}", traceback.format_exc()))
