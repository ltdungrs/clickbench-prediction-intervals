# -*- coding: utf-8 -*-
"""H08 r5c (copy of g4b_synth_r5b.py; generator and seeds UNCHANGED; only the core module and the T2 call differ) G4(a) pipeline check and G4b target identifiability on SYNTHETIC data only (no archive value is read).
Design = pilot (or sealed) cell pattern from the listing (pilot_design_r5b.json, unchanged). Generator (round-4 scenario parameters):
y = mu[s,q] ~ N(0,1) + a[m] ~ N(0,0.3) + sw_s * z[s,week] + c[s,m,week,q] ~ N(0,sig_c) + min(e2, e3), e ~ N(0, 0.02).
S0 sw=0,c=0 | S1 sw=0,c=0.03 | S2 sw=0.15 Gauss | S3 sw=0.15 t2/sqrt(3) | S4 sw=0.15*exp(N(0,1)) per system (heterogeneous) |
S5 (declared before any run, T3 check only) = S2 + per-system shift N(0, 0.30) on files dated after the cut.
Usage: python -I g4b_synth_r5c.py design.json scenario reps out.json   (seed per replicate = 20261127 + 1000*k + r)"""
import json, sys, time
import numpy as np
sys.path.insert(0, __file__.rsplit("\\", 1)[0] if "\\" in __file__ else __file__.rsplit("/", 1)[0])
import h08_r5c_core as C

SCEN = {"S0": (0.0, "gauss", False, 0.0, 0.0), "S1": (0.0, "gauss", False, 0.03, 0.0), "S2": (0.15, "gauss", False, 0.03, 0.0),
        "S3": (0.15, "t2", False, 0.03, 0.0), "S4": (0.15, "gauss", True, 0.03, 0.0), "S5": (0.15, "gauss", False, 0.03, 0.30)}


def gen(R, rng, sw, tail, het, sc, shift):
    d = R.d; S = len(d.sys); Q = d.Q; wk = np.unique(d.f_w); wi = np.searchsorted(wk, R.w)
    mu = rng.normal(0, 1, (S, Q)); a = rng.normal(0, 0.3, len(d.mach))
    sws = sw * (np.exp(rng.normal(0, 1, S)) if het else np.ones(S))
    z = rng.normal(0, 1, (S, len(wk))) if tail == "gauss" else rng.standard_t(2, (S, len(wk))) / np.sqrt(3.0)
    n = len(R.s); e = np.minimum(rng.normal(0, 0.02, n), rng.normal(0, 0.02, n))
    y = mu[R.s, R.r_q] + a[R.m] + sws[R.s] * z[R.s, wi] + rng.normal(0, sc, n) * (sc > 0) + e
    if shift > 0:
        y = y + np.where(R.pre, 0.0, rng.normal(0, shift, S)[R.s])
    return y


def main():
    dj = json.load(open(sys.argv[1])); k = sys.argv[2]; reps = int(sys.argv[3])
    d = C.Design(dj["files"], dj["H"], dj["cut_date"]); R = C.Rows(d); bidx = C.fam_boot_idx(len(d.fams))
    ki = int(k[1]); out = []; t0 = time.process_time()
    for r in range(reps):
        rng = np.random.default_rng(C.SEED + 1000 * ki + r); y = gen(R, rng, *SCEN[k])
        res, ctr, pc, rp = C.statements_holdout(y, R)
        t1, t1x = C.t1_decide(res, bidx)
        Zv, P, Yv, F1, F2 = C.t2_claims(y, R, ctr, pc, rp); t2, t2x, t2d = C.t2_decide(Zv, P, Yv, F1, F2, len(d.fams), bidx)
        t3 = C.t3(y, R)
        out.append({"rep": r, "cov": {m: res[m]["cov"] for m in ("RE-PI", "HB", "CONF")},
                    "p10fam": {m: float(np.nanpercentile(res[m]["cov_fam"], 10)) for m in ("RE-PI", "HB", "CONF")},
                    "is": {m: res[m]["is"] for m in ("RE-PI", "HB", "CONF")}, "finite": {m: res[m]["finite"] for m in ("RE-PI", "HB", "CONF")},
                    "eligible": {m: C.eligible(res[m]) for m in ("RE-PI", "HB", "CONF")}, "hb_rhat": res["_meta"]["hb_rhat"],
                    "conf_units": res["_meta"]["conf_units"], "campaign": rp["campaign"], "T1": t1, "T1x": t1x, "T2": t2, "T2x": t2x, "T2d": t2d,
                    "T3": t3["primary"][1], "T3cov": t3["primary"][0], "T3exH": t3["excl_H"][1]})
    json.dump({"design": dj["set"], "scenario": k, "reps": reps, "cpu_s": time.process_time() - t0, "out": out},
              open(sys.argv[4], "w", newline=chr(10)), indent=0)


if __name__ == "__main__":
    main()
