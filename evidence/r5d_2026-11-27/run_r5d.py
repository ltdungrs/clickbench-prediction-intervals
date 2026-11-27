# -*- coding: utf-8 -*-
"""H08 r5d run driver (frozen with prereg_r5d.json). Resumable: every stage writes <out>/<stage>.json atomically and is skipped on
rerun when that file exists; every downloaded file is written atomically and verified by its git blob sha1, so an interrupted run
resumes from the last checkpoint with the same inputs and the same seeds. Re-running never recomputes or changes a finished stage.
Usage (from any directory, one process, below-normal priority):
  python -I run_r5d.py --h08 <h08 dir> --phase pilot  --expect-prereg <sha256 of 00_meta/prereg_r5d.json>
  python -I run_r5d.py --h08 <h08 dir> --phase sealed --expect-prereg <sha256> --release <producer release file>
Phase pilot = P0 gates G0, G2, G3 (+ G1 scope count, + db-benchmark G0 count). It never writes coverage, interval scores, T1/T2/T3
outcomes or any effect size. Phase sealed = confirmatory T1, T3 and descriptive T2; it refuses to start without a GO stage file
and a producer release file."""
import argparse, csv, datetime, hashlib, io, json, math, os, re, sys, time, urllib.request, collections
import numpy as np

CB_COMMIT = "8efccc91ad98c25540a932b93d2ed1bd3cf2911b"
CB_TREE = "3ac1f70546061af55b3e847292aff83f9b283c64"
TREE_URL = f"https://api.github.com/repos/ClickHouse/ClickBench/git/trees/{CB_TREE}?recursive=1"
RAW = "https://raw.githubusercontent.com/ClickHouse/ClickBench/" + CB_COMMIT + "/{}"
DBB_URL = "https://raw.githubusercontent.com/duckdblabs/db-benchmark/2f05a6fca95116ab65e9cf8af53f9dc144a8023f/time.csv"
DBB_BLOB, DBB_BYTES = "9accf2e4653fd85e3396048895b5d17891c5d5e7", 9555344
EXPECT = {"pilot": (656, 1313411), "sealed": (1874, 3639506)}
MAX_BYTES = 15000000
UA = {"User-Agent": "research-check/1.0"}
PAT = re.compile(r"^([^/]+)/results/(\d{8})/([^/]+)\.json$"); EC2 = re.compile(r"^[a-z]+\d+[a-z]*\.[a-z0-9-]+$")


def sha256(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def blob_sha1(b):
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def put(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True); t = p + ".tmp"
    with open(t, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True)
    os.replace(t, p)


def get(url, tries=4):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except Exception as e:
            if k == tries - 1:
                raise
            time.sleep(5 * (k + 1))


def stage(out, name, fn):
    p = os.path.join(out, name + ".json")
    if os.path.exists(p):
        print(f"[skip] {name} (checkpoint {p})"); return json.load(open(p, encoding="utf-8"))
    t0 = time.process_time(); r = fn(); r["_cpu_s"] = time.process_time() - t0; r["_utc"] = datetime.datetime.utcnow().isoformat() + "Z"
    put(p, r); print(f"[done] {name}"); return r


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--h08", required=True); ap.add_argument("--phase", choices=["pilot", "sealed"], required=True)
    ap.add_argument("--expect-prereg", required=True); ap.add_argument("--release"); ap.add_argument("--design")
    a = ap.parse_args(); H8 = os.path.abspath(a.h08); E = os.path.join(H8, "evidence")
    out = os.path.join(E, "r5d_2026-11-27", "run", a.phase); raw = os.path.join(E, "r5d_2026-11-27", "raw")
    pre = os.path.join(H8, "00_meta", "prereg_r5d.json")
    if sha256(pre) != a.expect_prereg:
        sys.exit("ABORT: prereg_r5d.json sha256 mismatch")
    P = json.load(open(pre, encoding="utf-8"))
    for rel, h in P["frozen_hashes"].items():
        if sha256(os.path.join(H8, rel)) != h:
            sys.exit(f"ABORT: frozen file changed: {rel}")
    sys.path.insert(0, os.path.join(E, "r5c_2026-11-27"))
    import h08_r5c_core as C, load_clickbench_r5c as L
    dpath = a.design or os.path.join(E, "r5b_2026-11-27", f"{a.phase}_design_r5b.json")
    if a.design:
        print("DEVIATION: design override", a.design, sha256(a.design))
    dj = json.load(open(dpath, encoding="utf-8"))
    systems = sorted({f["system"] for f in dj["files"]})

    if a.phase == "sealed":
        go = os.path.join(E, "r5d_2026-11-27", "run", "pilot", "decision.json")
        if not (os.path.exists(go) and json.load(open(go))["decision"] == "GO" and a.release and os.path.exists(a.release)):
            sys.exit("ABORT: sealed phase needs pilot decision GO and a producer release file")

    def s_tree():
        tp = os.path.join(raw, "tree.json")
        if not os.path.exists(tp):
            b = get(TREE_URL); open(tp + ".tmp", "wb").write(b); os.replace(tp + ".tmp", tp)
        js = json.load(open(tp, encoding="utf-8"))
        if js.get("truncated"):
            sys.exit("ABORT: tree listing truncated")
        ent = [(e["path"], e["sha"], e.get("size", 0)) for e in js["tree"] if e["type"] == "blob"]
        files = []
        for p, s, z in ent:
            m = PAT.match(p)
            if m and m.group(1) in systems and EC2.match(m.group(3)) and not m.group(3).startswith(("aws.", "gcp.", "azure.")):
                files.append([p, s, z])
        n, b = len(files), sum(f[2] for f in files)
        ok = (n, b) == EXPECT[a.phase] or bool(a.design)
        r = {"tree_sha256": sha256(tp), "tree_sha256_r5": "dc2ab63d33a2fa8830e8eb6adcf95be8a741c9525dab72038f3bef7f172ef708",
             "files": sorted(files), "n": n, "bytes": b, "expected": EXPECT[a.phase], "listing_matches": ok}
        if not ok:
            put(os.path.join(out, "ABORT_listing.json"), r); sys.exit("ABORT: listing differs from the frozen listing")
        return r
    T = stage(out, "s1_listing", s_tree)

    def s_download():
        got = bad = 0; nbytes = 0
        for p, s, z in T["files"]:
            fp = os.path.join(raw, "clickbench", *p.split("/"))
            if os.path.exists(fp) and blob_sha1(open(fp, "rb").read()) == s:
                nbytes += os.path.getsize(fp); continue
            b = get(RAW.format(p))
            if blob_sha1(b) != s:
                bad += 1; continue
            os.makedirs(os.path.dirname(fp), exist_ok=True); open(fp + ".tmp", "wb").write(b); os.replace(fp + ".tmp", fp)
            got += 1; nbytes += len(b)
            if nbytes > MAX_BYTES:
                sys.exit("ABORT: download cap exceeded")
        if bad or abs(nbytes - T["bytes"]) > 0.10 * T["bytes"]:
            sys.exit(f"ABORT: {bad} blob-sha mismatches or size off by >10% ({nbytes} vs {T['bytes']}); rerun resumes")
        return {"downloaded_now": got, "bytes_on_disk": nbytes, "blob_sha_mismatch": bad}
    stage(out, "s2_download", s_download)

    def s_step0():
        p = os.path.join(E, "r5d_2026-11-27", "step0_lineage.json")
        if not os.path.exists(p):
            sys.exit("STOP: write step0_lineage.json (P0 step 0, README/scripts only, no result values), then rerun")
        s0 = json.load(open(p, encoding="utf-8")); emap = json.load(open(os.path.join(H8, "00_meta", "engine_map_r5.json"), encoding="utf-8"))
        capped = {f["system"] for k in ("pilot", "sealed") for f in json.load(open(os.path.join(E, "r5b_2026-11-27", f"{k}_design_r5b.json")))["files"]}
        need = sorted(s for s in capped if emap["systems"][s]["basis"] != "name")
        miss = sorted(set(need) - set(s0.get("checked", [])))
        if miss:
            sys.exit(f"STOP: step0 missing systems {miss}")
        if s0.get("corrections") and not a.design:
            sys.exit("STOP: step0 corrections exist; redraw with design_r5b.py on the corrected map (same seed), log a deviation, rerun with --design")
        return {"step0_sha256": sha256(p), "checked": len(need), "corrections": s0.get("corrections", [])}
    if a.phase == "pilot":
        stage(out, "s3_step0", s_step0)

    root = os.path.join(raw, "clickbench")
    kept, yfull, valid, rep = L.load(dj, root)
    d = C.Design(kept, dj["H"], dj["cut_date"]); R = C.Rows(d, valid); y = yfull[valid]
    bidx = C.fam_boot_idx(len(d.fams))

    if a.phase == "pilot":
        def s_g0():
            byw = collections.defaultdict(lambda: collections.defaultdict(set))
            for f in kept:
                byw[f["system"]][f["week"]].add(f["machine"])
            def crossed(s):
                multi = sorted(w for w, ms in byw[s].items() if len(ms) >= 2)
                return len(multi) >= 2 and any(len(byw[s][w] & byw[s][multi[-1]]) >= 2 for w in multi[:-1])
            keep_sys = sorted(s for s in systems if crossed(s))
            g0 = rep["parse_ok_share"] >= 0.95 and len(keep_sys) >= 17
            return {"loader_report": {k: (len(v) if isinstance(v, list) else v) for k, v in rep.items()},
                    "parse_fail_files": rep["parse_fail"], "dropped_lt22_files": rep["dropped_lt22"],
                    "systems_with_crossed_block": len(keep_sys), "systems_lost": sorted(set(systems) - set(keep_sys)), "G0_clickbench": g0}
        g0 = stage(out, "s4_G0", s_g0)

        def s_dbb():
            fp = os.path.join(raw, "dbbench", "time.csv")
            if not (os.path.exists(fp) and blob_sha1(open(fp, "rb").read()) == DBB_BLOB):
                b = get(DBB_URL)
                if blob_sha1(b) != DBB_BLOB or len(b) != DBB_BYTES:
                    sys.exit("ABORT: db-benchmark time.csv blob sha or size mismatch")
                os.makedirs(os.path.dirname(fp), exist_ok=True); open(fp + ".tmp", "wb").write(b); os.replace(fp + ".tmp", fp)
            keys = collections.defaultdict(set)
            for r in csv.DictReader(io.StringIO(open(fp, encoding="utf-8", errors="replace").read())):
                keys[(r["solution"], r["version"], r["machine_type"], r["task"], r["data"])].add(r["batch"])
            rep_keys = collections.Counter(k[0] for k, v in keys.items() if len(v) >= 2)
            nsol = sum(1 for v in rep_keys.values() if v >= 3)
            return {"keys_ge2_batches": int(sum(rep_keys.values())), "per_solution": dict(sorted(rep_keys.items())),
                    "solutions_with_ge3_keys": nsol, "dbb_scope": "full" if nsol >= 5 else "cut to per-machine RQ1 only (scope cut, not NO-GO)"}
        stage(out, "s5_dbbench", s_dbb)

        def s_g2():
            tau2_s, nu_s, VG_s, Qbar = C.tau2_stats(y, R, R.cal); rp = C.repi(tau2_s, VG_s, Qbar)
            fam_s = d.sys_fam; cb = []
            for row in bidx:
                w = np.bincount(row, minlength=len(d.fams))[fam_s].astype(float)
                ok1 = ~np.isnan(tau2_s) & (w > 0); ok2 = ~np.isnan(VG_s) & (w > 0)
                t2 = np.sum(w[ok1] * tau2_s[ok1]) / np.sum(w[ok1]) if ok1.any() else np.nan
                vg = np.sum(w[ok2] * VG_s[ok2]) / np.sum(w[ok2]) if ok2.any() else np.nan
                se2 = max((t2 - vg) / (1 - 1 / Qbar), 0.0); cb.append(max(vg - se2 / Qbar, 0.0))
            lo, hi = np.nanpercentile(cb, [2.5, 97.5])
            dd = []
            for f in kept:
                res = json.load(open(os.path.join(root, f["system"], "results", f["date"], f["machine"] + ".json"), encoding="utf-8"))["result"]
                for row in res:
                    t = [L._num(v) for v in list(row)[1:3]] if isinstance(row, (list, tuple)) and len(row) >= 3 else [None, None]
                    if t[0] is not None and t[1] is not None:
                        dd.append(math.log(max(t[0], L.FLOOR)) - math.log(max(t[1], L.FLOOR)))
            sig_try = float(np.sqrt(np.mean(np.square(dd)) / 2)) if dd else float("nan")
            g2 = bool(lo > 0 and math.sqrt(rp["campaign"]) >= sig_try)
            return {"campaign": rp["campaign"], "campaign_ci": [float(lo), float(hi)], "sqrt_campaign": math.sqrt(rp["campaign"]),
                    "sigma_try": sig_try, "n_try_pairs": len(dd), "se2": rp["se2"], "VG": rp["VG"], "Qbar": Qbar, "G2": g2}
        g2 = stage(out, "s6_G2", s_g2)

        def s_g3():
            res, ctr, pc, rp = C.statements_holdout(y, R)
            Zv = C.t2_claims(y, R, ctr, pc, rp)[0]
            fin = {k: res[k]["finite"] for k in ("RE-PI", "HB", "CONF")}
            ps, pcp = C.prior_stats(y, R.pre, R.cell, R.w); tm = ~R.pre & (pcp >= 1)
            sm = collections.defaultdict(set)
            for s, m in zip(R.s[tm], R.m[tm]):
                sm[int(s)].add(int(m))
            g1 = sum(1 for v in sm.values() if len(v) >= 2)
            return {"finite": fin, "n_test_rows": res["_meta"]["n_test"], "conf_units": res["_meta"]["conf_units"], "hb_conv": res["_meta"]["hb_conv"],
                    "t2_pairs": int(len(Zv)), "G3": bool(all(v >= 0.80 for v in fin.values()) and len(Zv) >= 30),
                    "G1_systems": g1, "G1_scope": "T3 kept" if g1 >= 10 else "T3 dropped (scope cut, not NO-GO)"}
        g3 = stage(out, "s7_G3", s_g3)

        def s_dec():
            if not g2["G2"]:
                dec = "KILL"
            elif not (g0["G0_clickbench"] and g3["G3"]):
                dec = "NO-GO"
            else:
                dec = "GO"
            return {"decision": dec, "G0": g0["G0_clickbench"], "G2": g2["G2"], "G3": g3["G3"]}
        print(json.dumps(stage(out, "decision", s_dec)))
        return

    def s_t1():
        res, ctr, pc, rp = C.statements_holdout(y, R); t1, x = C.t1_decide(res, bidx)
        Zv, Pp, Yv, F1, F2 = C.t2_claims(y, R, ctr, pc, rp)
        _, t2x, t2d = C.t2_decide(Zv, Pp, Yv, F1, F2, len(d.fams), bidx)
        cnt = np.stack([np.bincount(r, minlength=len(d.fams)) for r in bidx]).astype(float)
        W = np.where(F1[None, :] == F2[None, :], cnt[:, F1], cnt[:, F1] * cnt[:, F2]) if len(Zv) else np.zeros((1, 0))
        rr = (W @ Yv) / np.maximum(W.sum(1), 1e-12) if len(Zv) else np.array([np.nan])
        summ = {k: {"cov": res[k]["cov"], "p10fam": float(np.nanpercentile(res[k]["cov_fam"], 10)), "is": res[k]["is"],
                    "finite": res[k]["finite"], "eligible": C.eligible(res[k])} for k in ("RE-PI", "HB", "CONF")}
        return {"T1": t1, "T1x": x, "statements": summ, "meta": {k: v for k, v in res["_meta"].items() if k != "repi"}, "repi": rp,
                "T2_descriptive": {"r": t2d.get("r"), "r_ci": t2d.get("ci"), "pairs": int(len(Zv)), "reversals": int(Yv.sum()) if len(Zv) else 0,
                                   "reversal_rate": float(Yv.mean()) if len(Zv) else None,
                                   "reversal_rate_ci": [float(np.nanpercentile(rr, 2.5)), float(np.nanpercentile(rr, 97.5))],
                                   "brier": t2d.get("brier"), "rel": t2d.get("rel"), "res": t2d.get("res"), "unc": t2d.get("unc"),
                                   "citl": t2d.get("citl"), "mean_z": t2d.get("mean_z"), "label": "none (descriptive, underpowered; prereg_r5d T2)"}}
    stage(out, "t1_t2", s_t1)
    stage(out, "t3", lambda: {"T3": {k: list(v) for k, v in C.t3(y, R).items()}, "loader_report": {k: (len(v) if isinstance(v, list) else v) for k, v in rep.items()}})


if __name__ == "__main__":
    main()
