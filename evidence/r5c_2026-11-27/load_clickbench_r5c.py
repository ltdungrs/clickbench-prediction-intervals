# -*- coding: utf-8 -*-
"""H08 r5c real-data loader (frozen with prereg_r5c.json). Reads ClickBench result files laid out as
<root>/<system>/results/<YYYYMMDD>/<machine>.json for the files of a design (pilot_design_r5b.json / sealed_design_r5b.json) and
applies data_rules_B3 of prereg_r5b.json:
  t_hot = min of the non-null hot tries (tries 2 and 3); y = ln(max(t_hot, 0.001)); number of floored values reported (kept files only);
  a null try is dropped; both hot tries null -> the (file, query) row is missing (never imputed);
  a file with fewer than 22 of Q non-missing queries is dropped (removed from the design before Design() is built; H_s unchanged);
  parse failure (file absent, not JSON, no 'result' list, or len(result) != Q) -> file dropped and counted (feeds G0).
Values that are not finite non-negative numbers are treated as null. No value is imputed, nothing is downloaded here.
Returns (files_kept, y_full, valid, report): y_full/valid are file-major, query-minor arrays of length len(files_kept)*Q, ready for
Design(files_kept, H, cut) -> Rows(d, valid) -> analysis with y = y_full[valid]."""
import json, math, os
import numpy as np

FLOOR, MIN_Q = 0.001, 22


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0 else None


def load(design, root, Q=43):
    kept, ys, vs = [], [], []
    rep = {"files_in_design": len(design["files"]), "parse_fail": [], "dropped_lt22": [], "null_tries": 0, "missing_rows": 0,
           "floored": 0, "rows_valid": 0}
    for f in design["files"]:
        p = os.path.join(root, f["system"], "results", f["date"], f["machine"] + ".json")
        try:
            with open(p, encoding="utf-8") as fh:
                res = json.load(fh)["result"]
            if not isinstance(res, list) or len(res) != Q:
                raise ValueError("shape")
        except (OSError, ValueError, KeyError, TypeError):
            rep["parse_fail"].append(p); continue
        y = np.full(Q, np.nan); nt = fl = 0
        for q, row in enumerate(res):
            tries = list(row)[1:3] if isinstance(row, (list, tuple)) else []
            tries = tries + [None] * (2 - len(tries))
            vals = [_num(t) for t in tries]; nt += sum(v is None for v in vals)
            vals = [v for v in vals if v is not None]
            if vals:
                t = min(vals); fl += int(t < FLOOR); y[q] = math.log(max(t, FLOOR))
        ok = ~np.isnan(y)
        if ok.sum() < MIN_Q:
            rep["dropped_lt22"].append(p); continue
        rep["null_tries"] += nt; rep["floored"] += fl; rep["missing_rows"] += int((~ok).sum()); rep["rows_valid"] += int(ok.sum())
        kept.append(f); ys.append(y); vs.append(ok)
    rep["files_kept"] = len(kept)
    rep["parse_ok_share"] = 1 - len(rep["parse_fail"]) / max(len(design["files"]), 1)
    if not kept:
        return kept, np.zeros(0), np.zeros(0, bool), rep
    return kept, np.concatenate(ys), np.concatenate(vs), rep
