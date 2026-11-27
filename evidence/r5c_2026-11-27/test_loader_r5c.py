# -*- coding: utf-8 -*-
"""Tests for load_clickbench_r5c.py on a tiny HAND-MADE fixture (no archive data) plus a smoke test of the r5c core with missing rows
on the SYNTHETIC pilot design. Usage: python -I test_loader_r5c.py <evidence_dir>"""
import json, math, os, sys
import numpy as np
E = sys.argv[1]; sys.path.insert(0, E)
import load_clickbench_r5c as L
import h08_r5c_core as C

FX = os.path.join(E, "fixture"); Q = 43


def put(system, date, machine, result):
    d = os.path.join(FX, system, "results", date); os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, machine + ".json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"system": system, "date": date, "machine": machine, "result": result}, fh)


full = [[1.0, 0.5, 0.25] for _ in range(Q)]
nulls = [[1.0, 0.5, 0.25] for _ in range(Q)]; nulls[0] = [1.0, None, 0.3]; nulls[1] = [1.0, None, None]; nulls[2] = [0.2, 0.0002, 0.0004]
nulls[3] = [1.0, "x", 0.7]; nulls[4] = [1.0, -1, None]
sparse = [[None, None, None] for _ in range(Q)]
for q in range(21):
    sparse[q] = [1.0, 2.0, 3.0]
put("sysA", "20250101", "c6a.4xlarge", full)
put("sysA", "20250108", "c6a.4xlarge", nulls)
put("sysB", "20250101", "c6a.4xlarge", sparse)
put("sysB", "20250108", "c6a.4xlarge", full[:42])
os.makedirs(os.path.join(FX, "sysB", "results", "20250115"), exist_ok=True)
with open(os.path.join(FX, "sysB", "results", "20250115", "c6a.4xlarge.json"), "w", encoding="utf-8", newline="\n") as fh:
    fh.write("{not json")
files = [{"system": s, "family": s, "machine": "c6a.4xlarge", "week": w, "date": dt} for s, w, dt in
         (("sysA", 52, "20250101"), ("sysA", 53, "20250108"), ("sysB", 52, "20250101"), ("sysB", 53, "20250108"),
          ("sysB", 54, "20250115"), ("sysB", 55, "20250122"))]
kept, y, v, rep = L.load({"files": files}, FX, Q)
print("report:", {k: (len(x) if isinstance(x, list) else x) for k, x in rep.items()})
assert [f["date"] for f in kept] == ["20250101", "20250108"] and all(f["system"] == "sysA" for f in kept)
assert len(rep["parse_fail"]) == 3 and len(rep["dropped_lt22"]) == 1
assert len(y) == 2 * Q and v.sum() == 2 * Q - 2, v.sum()
r2 = y[Q:]
assert abs(r2[0] - math.log(0.3)) < 1e-12 and math.isnan(r2[1]) and abs(r2[2] - math.log(0.001)) < 1e-12
assert abs(r2[3] - math.log(0.7)) < 1e-12 and math.isnan(r2[4]) and abs(y[0] - math.log(0.25)) < 1e-12
assert rep["floored"] == 1 and rep["null_tries"] == 6 and rep["missing_rows"] == 2
print("fixture tests: PASS")

dj = json.load(open(os.path.join(E, "..", "r5b_2026-11-27", "pilot_design_r5b.json")))
d = C.Design(dj["files"], dj["H"], dj["cut_date"]); rng = np.random.default_rng(1)
yf = rng.normal(0, 1, d.nf * Q); val = rng.random(d.nf * Q) > 0.03
R0 = C.Rows(d); R1 = C.Rows(d, val); y1 = yf[val]
res, ctr, pc, rp = C.statements_holdout(y1, R1)
Zv, P, Yv, F1, F2 = C.t2_claims(y1, R1, ctr, pc, rp)
o, txt, _ = C.t2_decide(Zv, P, Yv, F1, F2, len(d.fams), C.fam_boot_idx(len(d.fams)))
t3 = C.t3(y1, R1)
assert len(R1.s) == val.sum() and np.isfinite(Zv).all() and len(Zv) > 0
assert o in ("calibrated", "over-confident", "under-confident", "inconclusive")
print("core smoke with 3% missing rows (synthetic pilot design, pure noise; outcomes deliberately NOT printed): rows", len(R1.s), "of",
      len(R0.s), "| T2 pairs", len(Zv), "| T3 evaluable", not math.isnan(t3["primary"][0]))
print("smoke test: PASS")
