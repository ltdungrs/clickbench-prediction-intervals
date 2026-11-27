# -*- coding: utf-8 -*-
"""Summarise synthetic G4(a) and G4b runs for r5c (rules in prereg_r5c.json, frozen before any r5c run).
Usage: python -I g4b_summary_r5c.py synth/<design>_S*.json
G4(a): RE-PI, HB, CONF mean family-weighted coverage within 0.95 +/- 0.02 in S0-S2.
G4b T1 (unchanged): >= 3 of the 4 T1 outcomes each in >= 5% of the S0-S4 pooled replicates.
G4b T2 (r5c): pooled S0-S4 'calibrated' >= 0.10 AND non-calibrated (over- or under-confident; 'inconclusive' does NOT count) >= 0.10
AND size check: non-calibrated share <= 0.10 in EACH of S0, S1, S2 (data simulated from the RE-PI model).
T3 (informative): both outcomes >= 10% over S0-S5."""
import json, sys, collections
import numpy as np

runs = {}
for p in sys.argv[1:]:
    j = json.load(open(p)); runs[j["scenario"]] = j
cpu = sum(j["cpu_s"] for j in runs.values())
M = ("RE-PI", "HB", "CONF")
print("design:", next(iter(runs.values()))["design"], "| scenarios:", sorted(runs), "| total CPU minutes:", round(cpu / 60, 1))
for k in sorted(runs):
    o = runs[k]["out"]
    print(f"{k}: n={len(o)} conf_units={o[0]['conf_units']} max HB rhat={max(r['hb_rhat'] for r in o):.3f} cpu_min={runs[k]['cpu_s'] / 60:.1f}")
    for m in M:
        print(f"   {m:6s} mean cov {np.mean([r['cov'][m] for r in o]):.3f} | mean p10 family cov {np.mean([r['p10fam'][m] for r in o]):.3f}"
              f" | mean IS {np.mean([r['is'][m] for r in o]):.3f} | eligible share {np.mean([r['eligible'][m] for r in o]):.3f}")
    for t in ("T1", "T2", "T3", "T3exH"):
        c = collections.Counter(r[t] for r in o); print(f"   {t}: " + ", ".join(f"{a} {b / len(o):.3f}" for a, b in sorted(c.items())))
    dd = [r["T2d"] for r in o if r["T2d"]]
    if dd:
        f = lambda key: np.mean([x[key] for x in dd])
        print(f"   T2 desc: mean r {f('r'):.3f} | mean CI width {np.mean([x['ci'][1] - x['ci'][0] for x in dd]):.3f} | pairs {dd[0]['pairs']}"
              f" | mean reversals {f('reversals'):.1f} | Brier {f('brier'):.3f} (REL {f('rel'):.4f} RES {f('res'):.4f} UNC {f('unc'):.3f})"
              f" | CITL mean(Y-p) {f('citl'):+.4f} | mean z {f('mean_z'):+.3f}")
    c = collections.Counter(r["T1x"] for r in o if r["T1x"] in ("eligibility only", "neither eligible"))
    print("   T1 decided by eligibility rule:", dict(c))
g4a_detail = {(k, m): round(float(np.mean([r["cov"][m] for r in runs[k]["out"]])), 3) for k in ("S0", "S1", "S2") for m in M}
g4a = all(abs(v - 0.95) <= 0.02 for v in g4a_detail.values())
pool = [r for k in ("S0", "S1", "S2", "S3", "S4") for r in runs[k]["out"]]; n = len(pool)
t1 = collections.Counter(r["T1"] for r in pool); t2 = collections.Counter(r["T2"] for r in pool)
t1_ok = sum(1 for o in ("replicates", "reverses", "equivalent", "inconclusive") if t1[o] / n >= 0.05)
cal = t2["calibrated"] / n; nonc = (t2["over-confident"] + t2["under-confident"]) / n
size = {k: round(sum(r["T2"] in ("over-confident", "under-confident") for r in runs[k]["out"]) / len(runs[k]["out"]), 3) for k in ("S0", "S1", "S2")}
size_ok = all(v <= 0.10 for v in size.values())
print("G4(a) pipeline:", "PASS" if g4a else "FAIL", g4a_detail)
print("G4b pooled S0-S4 n=%d T1:" % n, {k: round(v / n, 3) for k, v in sorted(t1.items())}, "| outcomes >= 5%:", t1_ok, "(need >= 3)")
print("G4b pooled S0-S4 T2:", {k: round(v / n, 3) for k, v in sorted(t2.items())}, "| calibrated", round(cal, 3), "non-calibrated", round(nonc, 3),
      "(each need >= 0.10) | size S0-S2 non-calibrated", size, "(each need <= 0.10)")
if "S5" in runs:
    p3 = [r for k in sorted(runs) for r in runs[k]["out"]]; t3 = collections.Counter(r["T3"] for r in p3)
    print("T3 pooled S0-S5:", {k: round(v / len(p3), 3) for k, v in sorted(t3.items())})
print("G4b T1:", "PASS" if t1_ok >= 3 else "FAIL", "| G4b T2:", "PASS" if (cal >= 0.10 and nonc >= 0.10 and size_ok) else "FAIL")
