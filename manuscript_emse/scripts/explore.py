"""EXPLORATORY analyses for the EMSE version (defined 2026-12-02, AFTER the sealed confirmatory results were known; NOT pre-registered).
Uses only the existing sealed data: raw ClickBench files at the pinned commit, re-loaded with the hash-frozen loader and core of r5c.
No frozen file is modified; the T1 statements are recomputed with the same core functions and the committed headline coverage values
are asserted equal before any split is reported. Writes:
  generated/explore.tex   \\newcommand macros (prefix Ex), the only way exploratory numbers enter main.tex
  generated/explore.json  machine-readable copy
  tables/tab_explore.tex  Table of subgroup coverages
  EXPLORATORY_LOG.md      what was run, when, why, and that it is not pre-registered
Splits (chosen from fields the archive actually carries: machine label, history length, timing magnitude):
  E1 CPU architecture of the machine label (Graviton 'c8g' labels = Arm; all others = x86)
  E2 bare-metal labels ('metal' in the label) vs virtualised instances
  E3 calibration history length n of the cell (1, 2-3, >= 4 earlier weeks)
  E4 magnitude of the prior-weeks mean hot time (< 0.1 s, 0.1-1 s, >= 1 s)
  E5 the pooled conformal quantile expressed as a multiplicative factor (practitioner reading of an interval half-width)
Run: python -I scripts/explore.py"""
import hashlib, json, os, re, sys
import numpy as np

MS = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); H8 = os.path.dirname(MS)
E = os.path.join(H8, "evidence"); R5D = os.path.join(E, "r5d_2026-11-27")
FROZEN = {
    os.path.join(E, "r5c_2026-11-27", "h08_r5c_core.py"): "697701cfe64fc6c2aa324351c1a9b98053ad6aa915ee6f301f782201f055f837",
    os.path.join(E, "r5c_2026-11-27", "load_clickbench_r5c.py"): "497620b972b36635387ad1a7239190e088861b115991ce02c0de9dcf25b6fb88",
    os.path.join(R5D, "design_step0", "sealed_design_r5b.json"): "741f3985e250c47ca1e392ee7f0181891d44acaea7cd3c4e1bf7846799263cc0",
}
for p, h in FROZEN.items():
    if hashlib.sha256(open(p, "rb").read()).hexdigest() != h:
        sys.exit(f"ABORT: frozen file hash mismatch {p}")
sys.path.insert(0, os.path.join(E, "r5c_2026-11-27"))
import h08_r5c_core as C, load_clickbench_r5c as L

dj = json.load(open(os.path.join(R5D, "design_step0", "sealed_design_r5b.json"), encoding="utf-8"))
t12 = json.load(open(os.path.join(R5D, "run", "sealed", "t1_t2.json"), encoding="utf-8"))
kept, yfull, valid, rep = L.load(dj, os.path.join(R5D, "raw", "clickbench"))
d = C.Design(kept, dj["H"], dj["cut_date"]); R = C.Rows(d, valid); y = yfull[valid]

# --- same computation as C.statements_holdout, keeping row-level arrays
ps, pc = C.prior_stats(y, R.cal, R.cell, R.w)
ctr = np.divide(ps, pc, out=np.zeros_like(ps), where=pc > 0)
test = R.hold & (pc >= 1)
tau2_s, nu_s, VG_s, Qbar = C.tau2_stats(y, R, R.cal); rp = C.repi(tau2_s, VG_s, Qbar)
yt = y[test]; ct = ctr[test]; nt = pc[test]; st = R.s[test]; mt = R.m[test]
hw = {"RE-PI": C.Z * np.sqrt(rp["tau2"] * (1 + 1 / nt))}
dr, rh, conv = C.hb_fit(tau2_s, C.nu_eff(tau2_s, nu_s, VG_s, Qbar)); hw["HB"] = C.hb_halfwidth(dr, st, nt)
cr = R.cal & (pc >= 1)
sc = np.abs(y[cr] - ctr[cr]) / np.sqrt(1 + 1 / pc[cr])
q, N = C.conf_q(sc, R.s[cr] * 100000 + R.w[cr]); hw["CONF"] = q * np.sqrt(1 + 1 / nt)
cov = {k: ((ct - h <= yt) & (yt <= ct + h)).astype(float) for k, h in hw.items()}
for k in hw:
    c, _ = C.famw(cov[k], st, d)
    assert abs(c - t12["statements"][k]["cov"]) < 1e-12, f"recomputed {k} coverage differs from committed t1_t2.json"

bidx = C.fam_boot_idx(len(d.fams))
mach = np.array(d.mach)
arm = np.array([bool(re.match(r"^[a-z]+\d+g", m)) for m in mach])[mt]
metal = np.array(["metal" in m for m in mach])[mt]
nbin = np.where(nt <= 1, 0, np.where(nt <= 3, 1, 2))
tsec = np.exp(ct); tbin = np.where(tsec < 0.1, 0, np.where(tsec < 1.0, 1, 2))
SPLITS = [("EOne", "Architecture", [("Arm", "Arm (Graviton)", arm), ("Xeightysix", "x86", ~arm)]),
          ("ETwo", "Instance type", [("Metal", "bare metal", metal), ("Virt", "virtualised", ~metal)]),
          ("EThree", "History", [("NOne", "1 week", nbin == 0), ("NTwoThree", "2--3 weeks", nbin == 1),
                                              ("NFour", "4+ weeks", nbin == 2)]),
          ("EFour", "Hot time", [("Fast", "$<$0.1 s", tbin == 0), ("Mid", "0.1--1 s", tbin == 1),
                                             ("Slow", "$\geq$1 s", tbin == 2)])]
MAC, OUT, ROWS_TAB = [], {}, []


def mac(name, val):
    MAC.append((name, val))


def fam_cov(k, mask):
    c, fm = C.famw(cov[k][mask], st[mask], d)
    bs = np.array([np.nanmean(fm[i]) for i in bidx])
    bs = bs[np.isfinite(bs)]
    return c, float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)), int(np.sum(np.isfinite(fm)))


for code, title, groups in SPLITS:
    for gcode, glab, mask in groups:
        n = int(mask.sum()); nsys = len(np.unique(st[mask]))
        rec = {"rows": n, "systems": nsys}
        for k, km in (("CONF", "Conf"), ("RE-PI", "Repi"), ("HB", "Hb")):
            c, lo, hi, nf = fam_cov(k, mask)
            rec[k] = {"cov": c, "lo": lo, "hi": hi, "families": nf}
            mac(f"Ex{code}{gcode}{km}", f"{c:.3f}"); mac(f"Ex{code}{gcode}{km}Lo", f"{lo:.3f}"); mac(f"Ex{code}{gcode}{km}Hi", f"{hi:.3f}")
        mac(f"Ex{code}{gcode}Rows", f"{n:,}".replace(",", "{,}")); mac(f"Ex{code}{gcode}Sys", str(nsys))
        mac(f"Ex{code}{gcode}Fam", str(rec["CONF"]["families"]))
        OUT[f"{code}.{gcode}"] = rec
        ROWS_TAB.append((title, glab, n, nsys, rec["CONF"]["families"], rec))

# E5: practitioner reading of the pooled conformal quantile (log scale -> multiplicative factor)
mac("ExConfQ", f"{q:.3f}"); mac("ExConfFactor", f"{np.exp(q):.2f}")
mac("ExConfFactorNOne", f"{np.exp(q * np.sqrt(2)):.2f}")
mac("ExFastThr", "0.1"); mac("ExSlowThr", "1")
mac("ExTestRows", f"{int(test.sum()):,}".replace(",", "{,}"))
OUT["E5"] = {"conf_q_log": q, "factor_n_large": float(np.exp(q)), "factor_n1": float(np.exp(q * np.sqrt(2))), "conf_units": N}
assert int(test.sum()) == t12["meta"]["n_test"]

with open(os.path.join(MS, "generated", "explore.tex"), "w", encoding="utf-8", newline="\n") as f:
    f.write("% Generated by scripts/explore.py (EXPLORATORY, not pre-registered). Do not edit.\n")
    for k, v in MAC:
        f.write("\\newcommand{\\%s}{%s}\n" % (k, v))
json.dump(OUT, open(os.path.join(MS, "generated", "explore.json"), "w"), indent=1)

lines = [r"\begin{table}[t]", r"\centering", r"\footnotesize",
         r"\caption{Exploratory subgroup coverage of the three 95\% interval statements on the hold-out week (not pre-registered;"
         r" defined after the confirmatory results were known). Family-weighted coverage with family-bootstrap 95\% percentile"
         r" intervals in brackets; rows, systems and families with test rows per subgroup. Subgroups are descriptive and overlap"
         r" across splits; no test was performed.}\label{tab:explore}",
         r"\scriptsize\setlength{\tabcolsep}{2.5pt}", r"\begin{tabular}{@{}lrrrlll@{}}", r"\toprule",
         r"Subgroup & Rows & Sys. & Fam. & CONF & RE-PI & HB \\"]
last = None
for title, glab, n, nsys, nf, rec in ROWS_TAB:
    cell = lambda k: f"{rec[k]['cov']:.3f} [{rec[k]['lo']:.2f}, {rec[k]['hi']:.2f}]"
    if title != last:
        lines += [r"\midrule", r"\multicolumn{7}{@{}l}{\emph{%s}} \\" % title]
    lines.append(f"\\quad {glab} & {n:,} & {nsys} & {nf} & {cell('CONF')} & {cell('RE-PI')} & {cell('HB')} \\\\")
    last = title
lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
open(os.path.join(MS, "tables", "tab_explore.tex"), "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")

log = f"""# H08 EXPLORATORY analysis log (generated by scripts/explore.py; do not edit by hand)

- Defined and run: 2026-12-02, for the Empirical Software Engineering version, AFTER the sealed confirmatory results (r5d, 2026-11-27)
  were known. These analyses are NOT pre-registered and are NOT part of any confirmatory decision (T1, T2, T3 are unchanged).
- Approved by the user on 2026-12-02 (manuscript expansion, "no new experiments, no data changes").
- Data: the same sealed set (sealed_design_r5b.json, raw ClickBench files at the pinned commit), loaded with the hash-frozen
  loader/core (hashes asserted). The T1 coverage of CONF, HB and RE-PI was recomputed and asserted equal to run/sealed/t1_t2.json
  before any split was computed. Test rows: {int(test.sum())} (equal to t1_t2.json meta.n_test).
- Splits were chosen from fields the archive carries (machine label, history length, timing magnitude); no other split was run,
  so there is no hidden multiplicity beyond the {sum(len(g) for _, _, g in SPLITS)} subgroups x 3 statements reported in Table tab:explore.
- Thresholds 0.1 s and 1 s (E4) and the history bins 1 / 2-3 / >=4 (E3) were set before computing the splits; they are
  conventional round values, not tuned.
- Family bootstrap: B = {C.B}, seed {C.SEED}, families resampled with replacement, percentile intervals (same as the confirmatory code).
- E5 converts the pooled conformal quantile q (log scale) to a multiplicative factor exp(q) (n large) and exp(q*sqrt(2)) (n = 1);
  q = {q:.6f} from {N} calibration units.
- Results (family-weighted coverage, CONF / RE-PI / HB):
""" + "\n".join(f"  - {k}: rows {v['rows']}, systems {v['systems']}, CONF {v['CONF']['cov']:.3f}, RE-PI {v['RE-PI']['cov']:.3f}, HB {v['HB']['cov']:.3f}"
                for k, v in OUT.items() if k != "E5") + "\n"
open(os.path.join(MS, "EXPLORATORY_LOG.md"), "w", encoding="utf-8", newline="\n").write(log)
print(log)
