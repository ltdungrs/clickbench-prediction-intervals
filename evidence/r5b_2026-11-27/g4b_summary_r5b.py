# -*- coding: utf-8 -*-
"""Summarise synthetic G4(a) and G4b runs. Usage: python -I g4b_summary_r5b.py synth/<design>_S*.json
G4(a): RE-PI, HB, CONF mean marginal coverage within 0.95 +/- 0.02 in S0-S2.
G4b (r5 thresholds, unchanged): over S0-S4 pooled, >= 3 of the 4 T1 outcomes each in >= 5% of replicates; T2 'calibrated' in >= 10% AND
a non-calibrated outcome (over- or under-confident; 'inconclusive' does NOT count) in >= 10%. T3 (added in r5b, informative): both
'transfers' and 'breaks' in >= 10% over S0-S5."""
import json, sys, collections
import numpy as np

runs = {}
for p in sys.argv[1:]:
    j = json.load(open(p)); runs[j["scenario"]] = j
cpu = sum(j["cpu_s"] for j in runs.values())
print("design:", next(iter(runs.values()))["design"], "| scenarios:", sorted(runs), "| total CPU minutes:", round(cpu / 60, 1))
for k in sorted(runs):
    o = runs[k]["out"]
    cov = {m: np.mean([r["cov"][m] for r in o]) for m in ("RE-PI", "HB", "CONF")}
    p10 = {m: np.mean([r["p10fam"][m] for r in o]) for m in ("RE-PI", "HB", "CONF")}
    isc = {m: np.mean([r["is"][m] for r in o]) for m in ("RE-PI", "HB", "CONF")}
    el = {m: np.mean([r["eligible"][m] for r in o]) for m in ("RE-PI", "HB", "CONF")}
    print(f"{k}: n={len(o)} conf_units={o[0]['conf_units']} max HB rhat={max(r['hb_rhat'] for r in o):.3f}")
    for m in ("RE-PI", "HB", "CONF"):
        print(f"   {m:6s} mean cov {cov[m]:.3f} | mean p10 family cov {p10[m]:.3f} | mean IS {isc[m]:.3f} | eligible share {el[m]:.3f}")
    for t in ("T1", "T2", "T3", "T3exH"):
        c = collections.Counter(r[t] for r in o); print(f"   {t}: " + ", ".join(f"{a} {b / len(o):.3f}" for a, b in sorted(c.items())))
    c = collections.Counter(r["T1x"] for r in o if r["T1x"] in ("eligibility only", "neither eligible"))
    print("   T1 decided by eligibility rule:", dict(c))
g4a = all(abs(np.mean([r["cov"][m] for r in runs[k]["out"]]) - 0.95) <= 0.02 for k in ("S0", "S1", "S2") for m in ("RE-PI", "HB", "CONF"))
pool = [r for k in ("S0", "S1", "S2", "S3", "S4") for r in runs[k]["out"]]; n = len(pool)
t1 = collections.Counter(r["T1"] for r in pool); t2 = collections.Counter(r["T2"] for r in pool)
t1_ok = sum(1 for o in ("replicates", "reverses", "equivalent", "inconclusive") if t1[o] / n >= 0.05)
nonc = (t2["over-confident"] + t2["under-confident"]) / n
print("G4(a) pipeline:", "PASS" if g4a else "FAIL")
print("G4b pooled S0-S4 n=%d T1:" % n, {k: round(v / n, 3) for k, v in sorted(t1.items())}, "| outcomes >= 5%:", t1_ok, "(need >= 3)")
print("G4b pooled S0-S4 T2:", {k: round(v / n, 3) for k, v in sorted(t2.items())}, "| calibrated", round(t2["calibrated"] / n, 3),
      "non-calibrated", round(nonc, 3), "(each need >= 0.10)")
if "S5" in runs:
    p3 = [r for k in sorted(runs) for r in runs[k]["out"]]; t3 = collections.Counter(r["T3"] for r in p3)
    print("T3 pooled S0-S5:", {k: round(v / len(p3), 3) for k, v in sorted(t3.items())})
print("G4b T1:", "PASS" if t1_ok >= 3 else "FAIL", "| G4b T2:", "PASS" if (t2["calibrated"] / n >= 0.10 and nonc >= 0.10) else "FAIL")
