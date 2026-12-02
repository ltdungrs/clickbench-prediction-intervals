"""Single source of every number printed in the manuscript.

Reads ONLY committed outputs of the H08 r5d run (run/sealed/*.json, run/pilot/*.json), the frozen design files, the committed
synthetic G4b stdout files of r5b/r5c, the committed worker log, and (for counts that the stage files do not store) the raw
ClickBench files re-loaded with the FROZEN loader/core (hash-checked first). Every recomputed headline value is asserted equal to
the committed value before any count is used. Writes:
  generated/numbers.tex   \\newcommand macros used by main.tex (no number is typed in main.tex)
  generated/numbers.json  machine-readable copy
  CLAIMS_TRACE.md         macro -> value -> source file#key -> derivation
Run: python -I scripts/derive_numbers.py   (from the manuscript folder or anywhere)."""
import hashlib, json, os, re, sys

MS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H8 = os.path.dirname(MS)
E = os.path.join(H8, "evidence")
R5D = os.path.join(E, "r5d_2026-11-27")
SEALED = os.path.join(R5D, "run", "sealed"); PILOT = os.path.join(R5D, "run", "pilot")
FROZEN = {
    os.path.join(E, "r5c_2026-11-27", "h08_r5c_core.py"): "697701cfe64fc6c2aa324351c1a9b98053ad6aa915ee6f301f782201f055f837",
    os.path.join(E, "r5c_2026-11-27", "load_clickbench_r5c.py"): "497620b972b36635387ad1a7239190e088861b115991ce02c0de9dcf25b6fb88",
    os.path.join(R5D, "design_step0", "sealed_design_r5b.json"): "741f3985e250c47ca1e392ee7f0181891d44acaea7cd3c4e1bf7846799263cc0",
}
ROWS = []   # (macro, printed, source, derivation)
NUM = {}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def rel(p):
    return os.path.relpath(p, H8).replace("\\", "/")


def J(p):
    return json.load(open(p, encoding="utf-8"))


def put(macro, value, fmt, src, how="read directly"):
    s = fmt.format(value) if not isinstance(value, str) else value
    s = s.replace("-", "\\textminus{}") if re.match(r"^-\d", s) else s
    NUM[macro] = value if not isinstance(value, float) else round(value, 10)
    ROWS.append((macro, s, src, how))


def main():
    for p, h in FROZEN.items():
        if sha(p) != h:
            sys.exit(f"ABORT: frozen file hash mismatch {p}")
    t12p = os.path.join(SEALED, "t1_t2.json"); t3p = os.path.join(SEALED, "t3.json")
    t12 = J(t12p); t3 = J(t3p); s1 = J(os.path.join(SEALED, "s1_listing.json")); s2 = J(os.path.join(SEALED, "s2_download.json"))
    S = t12["statements"]; T2 = t12["T2_descriptive"]; RP = t12["repi"]; M = t12["meta"]; LR = t3["loader_report"]
    a, b = rel(t12p), rel(t3p)

    # --- T1 statements
    for k, m in (("CONF", "Conf"), ("HB", "Hb"), ("RE-PI", "Repi")):
        put(f"{m}Cov", S[k]["cov"], "{:.3f}", f"{a}#statements.{k}.cov")
        put(f"{m}Pten", S[k]["p10fam"], "{:.3f}", f"{a}#statements.{k}.p10fam")
        put(f"{m}IS", S[k]["is"], "{:.3f}", f"{a}#statements.{k}.is")
        put(f"{m}Finite", S[k]["finite"], "{:.2f}", f"{a}#statements.{k}.finite")
        put(f"{m}Elig", "yes" if S[k]["eligible"] else "no", "{}", f"{a}#statements.{k}.eligible")
    assert t12["T1"] == "replicates" and t12["T1x"] == "eligibility only"
    put("TOneOutcome", "replicates by eligibility", "{}", f"{a}#T1 + T1x", "T1='replicates', T1x='eligibility only'")
    put("HbRhat", M["hb_rhat"], "{:.4f}", f"{a}#meta.hb_rhat")
    put("ConfUnits", M["conf_units"], "{:,}", f"{a}#meta.conf_units")
    put("NTest", M["n_test"], "{:,}", f"{a}#meta.n_test")

    # --- T2 descriptive
    put("TwoPairs", T2["pairs"], "{}", f"{a}#T2_descriptive.pairs")
    put("TwoRev", T2["reversals"], "{}", f"{a}#T2_descriptive.reversals")
    assert abs(T2["reversals"] / T2["pairs"] - T2["reversal_rate"]) < 1e-12
    put("TwoRate", T2["reversal_rate"], "{:.3f}", f"{a}#T2_descriptive.reversal_rate", "unweighted reversals/pairs (asserted)")
    put("TwoRateLo", T2["reversal_rate_ci"][0], "{:.3f}", f"{a}#T2_descriptive.reversal_rate_ci[0]", "family-weighted bootstrap percentile")
    put("TwoRateHi", T2["reversal_rate_ci"][1], "{:.3f}", f"{a}#T2_descriptive.reversal_rate_ci[1]")
    put("TwoR", T2["r"], "{:.3f}", f"{a}#T2_descriptive.r")
    put("TwoRLo", T2["r_ci"][0], "{:.3f}", f"{a}#T2_descriptive.r_ci[0]")
    put("TwoRHi", T2["r_ci"][1], "{:.3f}", f"{a}#T2_descriptive.r_ci[1]")
    put("TwoBrier", T2["brier"], "{:.3f}", f"{a}#T2_descriptive.brier")
    put("TwoRel", T2["rel"], "{:.3f}", f"{a}#T2_descriptive.rel")
    put("TwoRes", T2["res"], "{:.3f}", f"{a}#T2_descriptive.res")
    put("TwoUnc", T2["unc"], "{:.3f}", f"{a}#T2_descriptive.unc")
    put("TwoCitl", T2["citl"], "{:.3f}", f"{a}#T2_descriptive.citl")
    put("TwoMeanZ", T2["mean_z"], "{:.3f}", f"{a}#T2_descriptive.mean_z")
    bss = 1 - T2["brier"] / T2["unc"]
    put("TwoBSS", bss, "{:.3f}", f"{a}#T2_descriptive.brier,unc", "1 - brier/unc from unrounded brier, unc (text + Table 4 note say so)")
    msum = T2["rel"] - T2["res"] + T2["unc"]
    put("TwoMurphySum", msum, "{:.4f}", f"{a}#T2_descriptive.rel,res,unc", "rel - res + unc")
    put("TwoMurphyResid", T2["brier"] - msum, "{:.4f}", f"{a}#T2_descriptive", "brier - (rel - res + unc); binning residual")

    # --- RE-PI split / regime flag (C5)
    put("RepiCampaign", RP["campaign"], "{:.3f}", f"{a}#repi.campaign")
    put("RepiSeTwo", RP["se2"], "{:.3f}", f"{a}#repi.se2")
    put("RepiRho", RP["campaign"] / (RP["campaign"] + RP["se2"]), "{:.3f}", f"{a}#repi.campaign,se2", "campaign/(campaign+se2), pooled, from unrounded components (text says so)")
    put("RepiTauTwo", RP["tau2"], "{:.3f}", f"{a}#repi.tau2")
    put("RepiQbar", RP["Qbar"], "{:.1f}", f"{a}#repi.Qbar")

    # --- T3
    assert t3["T3"]["primary"][1] == "breaks" and t3["T3"]["excl_H"][1] == "breaks"
    put("TThreePrim", t3["T3"]["primary"][0], "{:.3f}", f"{b}#T3.primary[0]")
    put("TThreeExcl", t3["T3"]["excl_H"][0], "{:.3f}", f"{b}#T3.excl_H[0]")

    # --- listing / download / loader
    put("ListN", s1["n"], "{:,}", f"{rel(os.path.join(SEALED, 's1_listing.json'))}#n")
    put("ListBytes", s1["bytes"], "{:,}", f"{rel(os.path.join(SEALED, 's1_listing.json'))}#bytes")
    listed_sys = sorted({f[0].split("/")[0] for f in s1["files"]})
    put("ListSys", len(listed_sys), "{}", f"{rel(os.path.join(SEALED, 's1_listing.json'))}#files[*][0]", "distinct first path component")
    put("BlobBad", s2["blob_sha_mismatch"], "{}", f"{rel(os.path.join(SEALED, 's2_download.json'))}#blob_sha_mismatch")
    for k, m, f in (("files_in_design", "DesignFiles", "{:,}"), ("files_kept", "KeptFiles", "{:,}"), ("parse_ok_share", "ParseShare", "{:.3f}"),
                    ("rows_valid", "RowsValid", "{:,}"), ("dropped_lt22", "DroppedLtTT", "{}"), ("parse_fail", "ParseFail", "{}"),
                    ("missing_rows", "MissingRows", "{:,}"), ("null_tries", "NullTries", "{:,}"), ("floored", "Floored", "{}")):
        put(m, LR[k], f, f"{b}#loader_report.{k}")

    # --- recomputation with the frozen loader/core for counts not stored in stage files
    sys.path.insert(0, os.path.join(E, "r5c_2026-11-27"))
    import numpy as np
    import h08_r5c_core as C, load_clickbench_r5c as L
    dpath = os.path.join(R5D, "design_step0", "sealed_design_r5b.json"); dj = J(dpath)
    put("DesignSys", len({f["system"] for f in dj["files"]}), "{}", f"{rel(dpath)}#files[*].system")
    put("DesignFam", len({f["family"] for f in dj["files"]}), "{}", f"{rel(dpath)}#files[*].family")
    put("CutDate", f"{dj['cut_date'][:4]}-{dj['cut_date'][4:6]}-{dj['cut_date'][6:]}", "{}", f"{rel(dpath)}#cut_date")
    raw = os.path.join(R5D, "raw", "clickbench")
    kept, yfull, valid, rep = L.load(dj, raw)
    assert len(kept) == LR["files_kept"] and int(np.sum(valid)) == LR["rows_valid"], "loader mismatch vs committed t3.json"
    d = C.Design(kept, dj["H"], dj["cut_date"]); R = C.Rows(d, valid); y = yfull[valid]
    rec = C.t3(y, R)
    assert abs(rec["primary"][0] - t3["T3"]["primary"][0]) < 1e-12 and abs(rec["excl_H"][0] - t3["T3"]["excl_H"][0]) < 1e-12
    res, ctr, pc, rp = C.statements_holdout(y, R)
    for k in ("CONF", "HB", "RE-PI"):
        assert abs(res[k]["cov"] - S[k]["cov"]) < 1e-12 and abs(res[k]["is"] - S[k]["is"]) < 1e-12
    how = "frozen loader+core on raw (hash-checked); headline values asserted equal to committed JSON"
    put("AnaSys", len(d.sys), "{}", "raw/clickbench via load_clickbench_r5c.load + h08_r5c_core.Design", how)
    put("AnaFam", len(d.fams), "{}", "raw/clickbench via load_clickbench_r5c.load + h08_r5c_core.Design", how)
    _, pcp = C.prior_stats(y, R.pre, R.cell, R.w)
    for lab, tm, m in (("primary", ~R.pre & (pcp >= 1), "Prim"), ("excl_H", ~R.pre & ~R.hold & (pcp >= 1), "Excl")):
        ss = np.unique(R.s[tm]); ff = np.unique(d.sys_fam[ss])
        put(f"TThree{m}Rows", int(tm.sum()), "{:,}", f"h08_r5c_core.t3 mask '{lab}' on raw", how)
        put(f"TThree{m}Sys", len(ss), "{}", f"h08_r5c_core.t3 mask '{lab}' on raw", how)
        put(f"TThree{m}Fam", len(ff), "{}", f"h08_r5c_core.t3 mask '{lab}' on raw", how)
    fam = {k: [None if np.isnan(v) else float(v) for v in res[k]["cov_fam"]] for k in ("CONF", "HB", "RE-PI")}
    json.dump({"families": d.fams, "cov_fam": fam}, open(os.path.join(MS, "generated", "cov_fam.json"), "w"), indent=1)
    put("FamBelowEighty", int(sum(1 for v in fam["HB"] if v is not None and v < 0.80)), "{}", "generated/cov_fam.json#HB",
        "count of families with HB coverage < 0.80; " + how)
    put("FamWithTest", int(sum(1 for v in fam["CONF"] if v is not None)), "{}", "generated/cov_fam.json#CONF", "families with test rows")

    # --- pilot
    pg0 = J(os.path.join(PILOT, "s4_G0.json")); pg2 = J(os.path.join(PILOT, "s6_G2.json")); pg3 = J(os.path.join(PILOT, "s7_G3.json"))
    pdec = J(os.path.join(PILOT, "decision.json")); ps0 = J(os.path.join(PILOT, "s3_step0.json")); pdb = J(os.path.join(PILOT, "s5_dbbench.json"))
    pp = "evidence/r5d_2026-11-27/run/pilot/"
    assert pdec["decision"] == "GO"
    put("PilotDecision", pdec["decision"], "{}", pp + "decision.json#decision")
    pdj = J(os.path.join(R5D, "design_step0", "pilot_design_r5b.json"))
    put("PilotSys", len({f["system"] for f in pdj["files"]}), "{}", "evidence/r5d_2026-11-27/design_step0/pilot_design_r5b.json#files[*].system")
    put("PilotFam", len({f["family"] for f in pdj["files"]}), "{}", "evidence/r5d_2026-11-27/design_step0/pilot_design_r5b.json#files[*].family")
    put("PilotDesignFiles", pg0["loader_report"]["files_in_design"], "{}", pp + "s4_G0.json#loader_report.files_in_design")
    put("PilotKept", pg0["loader_report"]["files_kept"], "{}", pp + "s4_G0.json#loader_report.files_kept")
    put("PilotParse", pg0["loader_report"]["parse_ok_share"], "{:.3f}", pp + "s4_G0.json#loader_report.parse_ok_share")
    put("PilotCrossed", pg0["systems_with_crossed_block"], "{}", pp + "s4_G0.json#systems_with_crossed_block")
    put("PilotCampaign", pg2["campaign"], "{:.3f}", pp + "s6_G2.json#campaign")
    put("PilotCampLo", pg2["campaign_ci"][0], "{:.3f}", pp + "s6_G2.json#campaign_ci[0]")
    put("PilotCampHi", pg2["campaign_ci"][1], "{:.3f}", pp + "s6_G2.json#campaign_ci[1]")
    put("PilotSqrtCamp", pg2["sqrt_campaign"], "{:.3f}", pp + "s6_G2.json#sqrt_campaign")
    put("PilotSigTry", pg2["sigma_try"], "{:.3f}", pp + "s6_G2.json#sigma_try")
    put("PilotRatio", pg2["sqrt_campaign"] / pg2["sigma_try"], "{:.1f}", pp + "s6_G2.json#sqrt_campaign,sigma_try", "sqrt_campaign / sigma_try")
    put("PilotTryPairs", pg2["n_try_pairs"], "{:,}", pp + "s6_G2.json#n_try_pairs")
    put("PilotFiniteMin", min(pg3["finite"].values()), "{:.2f}", pp + "s7_G3.json#finite", "min over methods")
    put("PilotPairs", pg3["t2_pairs"], "{}", pp + "s7_G3.json#t2_pairs")
    put("PilotGOne", pg3["G1_systems"], "{}", pp + "s7_G3.json#G1_systems")
    put("StepZeroChecked", ps0["checked"], "{}", pp + "s3_step0.json#checked")
    put("StepZeroCorr", len(ps0["corrections"]), "{}", pp + "s3_step0.json#corrections", "list length")
    put("DbbSolutions", pdb["solutions_with_ge3_keys"], "{}", pp + "s5_dbbench.json#solutions_with_ge3_keys")
    em0 = J(os.path.join(H8, "00_meta", "engine_map_r5.json")); em1 = J(os.path.join(R5D, "design_step0", "engine_map_r5d_step0.json"))
    def nfam(em):
        sysd = em["systems"]; return len({v["engine"] if isinstance(v, dict) and "engine" in v else v for v in sysd.values()})
    try:
        put("FamBefore", nfam(em0), "{}", "00_meta/engine_map_r5.json#systems[*].engine", "distinct engines (all mapped systems)")
        put("FamAfter", nfam(em1), "{}", "evidence/r5d_2026-11-27/design_step0/engine_map_r5d_step0.json#systems[*].engine", "distinct engines")
    except Exception as ex:
        print("engine map count skipped:", ex)

    # --- synthetic G4b history (committed stdout of r5b / r5c)
    def grab(path, pat):
        m = re.search(pat, open(path, encoding="utf-8").read())
        if not m:
            sys.exit(f"ABORT: pattern not found in {path}: {pat}")
        return m
    c5p = os.path.join(E, "r5c_2026-11-27", "g4b_pilot_r5c_stdout.txt"); c5s = os.path.join(E, "r5c_2026-11-27", "g4b_sealed_r5c_stdout.txt")
    b5p = os.path.join(E, "r5b_2026-11-27", "g4b_pilot_stdout.txt"); b5s = os.path.join(E, "r5b_2026-11-27", "g4b_sealed_stdout.txt")
    pat = r"G4b pooled S0-S4 T2: .*\| calibrated ([\d.]+) non-calibrated ([\d.]+)"
    for p, m in ((c5p, "Pilot"), (c5s, "Sealed")):
        g = grab(p, pat)
        put(f"SynCal{m}", float(g.group(1)), "{:.3f}", rel(p) + "#'G4b pooled S0-S4 T2' line", "regex")
        put(f"SynNonCal{m}", float(g.group(2)), "{:.3f}", rel(p) + "#'G4b pooled S0-S4 T2' line", "regex")
        pairs = grab(p, r"pairs (\d+)").group(1)
        put(f"SynPairs{m}", int(pairs), "{}", rel(p) + "#'T2 desc ... pairs' line", "regex")
        widths = [float(x) for x in re.findall(r"S[0-4]: n=.*?\n(?:.*\n)*?\s+T2 desc: mean r [\d.]+ \| mean CI width ([\d.]+)", open(p).read())][:5]
        put(f"SynWidthMin{m}", min(widths), "{:.2f}", rel(p) + "#'T2 desc' lines S0-S4", "min over S0-S4")
        put(f"SynWidthMax{m}", max(widths), "{:.2f}", rel(p) + "#'T2 desc' lines S0-S4", "max over S0-S4")
    for p, m in ((b5p, "Pilot"), (b5s, "Sealed")):
        g = grab(p, pat)
        put(f"SlopeNonCal{m}", float(g.group(2)), "{:.3f}", rel(p) + "#'G4b pooled S0-S4 T2' line", "regex (r5b logistic-slope test)")
    g = grab(c5p, r"\('S2', 'RE-PI'\): ([\d.]+)"); put("GFourRepiPilotSTwo", float(g.group(1)), "{:.3f}", rel(c5p) + "#G4(a) line", "regex")
    grab(c5p, r"G4\(a\) pipeline: PASS")
    dev = round(abs(float(g.group(1)) - 0.95), 3)
    if dev > 0.02:
        sys.exit("ABORT: RE-PI pilot S2 outside 0.95 +/- 0.02 but G4(a) printed PASS")
    put("GFourRepiPilotDev", dev, "{:.3f}", rel(c5p) + "#G4(a) line ('G4(a) pipeline: PASS')",
        "abs(value - 0.95), band 0.02 per g4b_summary_r5c.py abs(v-0.95) <= 0.02")
    g = grab(c5s, r"\('S2', 'HB'\): ([\d.]+)"); put("GFourHbSealedSTwo", float(g.group(1)), "{:.3f}", rel(c5s) + "#G4(a) line", "regex")
    g = grab(c5s, r"G4b pooled S0-S4 n=\d+ T1: \{([^}]*)\}")
    t1syn = dict((k.strip(" '"), float(v)) for k, v in (kv.split(":") for kv in g.group(1).split(",")))
    put("SynTOneRepSealed", t1syn["replicates"], "{:.3f}", rel(c5s) + "#'G4b pooled S0-S4 n=1000 T1' line", "regex")

    # --- run log (committed markdown)
    wl = os.path.join(R5D, "worker_log_sealed.md")
    g = grab(wl, r"wall ([\d.]+) s; process CPU ([\d.]+) s")
    put("SealedWall", float(g.group(1)), "{:.0f}", rel(wl) + "#'Run' block", "regex")
    put("SealedCPU", float(g.group(2)), "{:.1f}", rel(wl) + "#'Run' block", "regex")

    # --- write outputs
    with open(os.path.join(MS, "generated", "numbers.tex"), "w", encoding="utf-8", newline="\n") as f:
        f.write("% Generated by scripts/derive_numbers.py. Do not edit.\n")
        for mac, s, _, _ in ROWS:
            f.write("\\newcommand{\\%s}{%s}\n" % (mac, s.replace(",", "{,}") if re.match(r"^\d{1,3}(,\d{3})+$", s) else s))
    json.dump(NUM, open(os.path.join(MS, "generated", "numbers.json"), "w"), indent=1)
    with open(os.path.join(MS, "CLAIMS_TRACE.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# Claims-to-evidence trace (generated by scripts/derive_numbers.py; do not edit)\n\n"
                "Paths are relative to specs_learning/submitted/h08_gum_uncertainty_latency/. Every macro below is the only way a number enters\n"
                "main.tex; scripts/check_manuscript.py fails the build if a bare decimal number appears in the body outside these macros\n"
                "(years, section/table/figure numbers, sample sizes in method definitions and pre-registered thresholds are listed as\n"
                "constants in that script).\n\n")
        f.write("| Macro | Printed | Source (file#key) | Derivation |\n|---|---|---|---|\n")
        for mac, s, src, how in ROWS:
            f.write(f"| \\{mac} | {s} | {src} | {how} |\n")
    print(f"wrote {len(ROWS)} macros")


if __name__ == "__main__":
    main()
