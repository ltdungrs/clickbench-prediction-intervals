# -*- coding: utf-8 -*-
"""H08 r5b FROZEN analysis core (hashed with prereg_r5b.json). numpy 2.2.6 + scipy 1.16.3 (norm only), Python 3.11.9.
Long format: one row per (file kept by the tie rule, query); y = ln(max(t_hot, 0.001)), t_hot = min of the non-null hot tries t2, t3.
Statements: RE-PI (pooled method of moments, normal PI), HB (conjugate hierarchical Bayes, numpy Gibbs), CONF (split conformal,
system-week calibration units, pooled-CDF quantile). Weighting: family-weighted (rows -> system mean -> family mean -> mean over
families). Bootstrap: families resampled with replacement, B = 2000, seed 20261127."""
import numpy as np
from scipy.stats import norm

ALPHA, Z = 0.05, 1.959963984540054
SEED, B = 20261127, 2000


class Design:
    """Fixed index structures from a design file (listing only); y changes per replicate or comes from the real data."""

    def __init__(self, files, H, cut_date, Q=43):
        self.Q = Q
        sy = sorted({f["system"] for f in files}); self.sys = sy; si = {s: i for i, s in enumerate(sy)}
        fa = sorted({f["family"] for f in files}); self.fams = fa; fi = {f: i for i, f in enumerate(fa)}
        ma = sorted({f["machine"] for f in files}); self.mach = ma; mi = {m: i for i, m in enumerate(ma)}
        self.sys_fam = np.zeros(len(sy), int)
        for f in files:
            self.sys_fam[si[f["system"]]] = fi[f["family"]]
        self.nf = len(files)
        self.f_s = np.array([si[f["system"]] for f in files]); self.f_m = np.array([mi[f["machine"]] for f in files])
        self.f_w = np.array([f["week"] for f in files]); self.f_pre = np.array([f["date"] <= cut_date for f in files])
        self.Hs = np.array([H[s] for s in sy])
        self.f_H = self.f_w == self.Hs[self.f_s]
        self.f_cal = self.f_w < self.Hs[self.f_s]


class Rows:
    def __init__(self, d):
        Q = d.Q; F = d.nf
        self.r_f = np.repeat(np.arange(F), Q); self.r_q = np.tile(np.arange(Q), F)
        self.s = d.f_s[self.r_f]; self.m = d.f_m[self.r_f]; self.w = d.f_w[self.r_f]
        self.cell = (self.s * len(d.mach) + self.m) * Q + self.r_q
        self.cal = d.f_cal[self.r_f]; self.hold = d.f_H[self.r_f]; self.pre = d.f_pre[self.r_f]
        self.d = d


def prior_stats(y, calmask, cellid, week):
    """Per row: sum and count of the same cell's rows in calmask with an earlier week (tie rule => one row per cell-week)."""
    n = len(y); idx = np.lexsort((week, cellid))
    ys = np.where(calmask, y, 0.0)[idx]; cs = calmask[idx].astype(float); cid = cellid[idx]
    start = np.r_[True, cid[1:] != cid[:-1]]; grp = np.cumsum(start) - 1
    csum = np.cumsum(ys); ccnt = np.cumsum(cs)
    ps = csum - ys; pc = ccnt - cs
    ps = ps - ps[start][grp]; pc = pc - pc[start][grp]
    out_s = np.empty(n); out_c = np.empty(n); out_s[idx] = ps; out_c[idx] = pc
    return out_s, out_c


def tau2_stats(y, R, mask):
    """tau2_s: per system, mean over cells (n >= 2 weeks in mask) of sum D^2/(n-1), D = deviation from the cell mean.
    nu_s = sum over machines of (weeks - 1). VG_s: between-week variance of the per-(system, machine, week) query-mean deviation.
    Qbar: mean number of queries per (system, machine, week) group."""
    d = R.d; S = len(d.sys); nc = int(R.cell.max()) + 1; M = len(d.mach)
    mk = mask.astype(float)
    cnt = np.bincount(R.cell, mk, nc); sm = np.bincount(R.cell, y * mk, nc)
    mu = np.divide(sm, cnt, out=np.zeros(nc), where=cnt > 0)
    D = y - mu[R.cell]; ok = mask & (cnt[R.cell] >= 2)
    ss_cell = np.bincount(R.cell, np.where(ok, D * D, 0.0), nc)
    good = cnt >= 2
    v_cell = np.zeros(nc); v_cell[good] = ss_cell[good] / (cnt[good] - 1)
    cell_sys = (np.arange(nc) // d.Q) // M
    vs = np.bincount(cell_sys[good], v_cell[good], S); vc = np.bincount(cell_sys[good], None, S)
    tau2_s = np.full(S, np.nan); tau2_s[vc > 0] = vs[vc > 0] / vc[vc > 0]
    key = np.where(ok, (R.s * M + R.m) * 100000 + R.w, -1)
    uk, inv = np.unique(key, return_inverse=True)
    gq = np.bincount(inv, np.where(ok, D, 0.0)); gn = np.bincount(inv, ok.astype(float))
    valid = uk >= 0
    G = np.divide(gq, gn, out=np.zeros_like(gq), where=gn > 0)
    smk = np.where(valid, uk // 100000, -1)
    su, sinv = np.unique(smk, return_inverse=True)
    nw = np.bincount(sinv, valid.astype(float)); ssg = np.bincount(sinv, np.where(valid, G * G, 0.0))
    okg = (su >= 0) & (nw >= 2)
    vg = np.zeros(len(su)); vg[okg] = ssg[okg] / (nw[okg] - 1)
    ssys = np.where(su >= 0, su // M, 0)
    nu_s = np.bincount(ssys[okg], nw[okg] - 1, S)
    vgs = np.bincount(ssys[okg], vg[okg], S); vgc = np.bincount(ssys[okg], None, S)
    VG_s = np.full(S, np.nan); VG_s[vgc > 0] = vgs[vgc > 0] / vgc[vgc > 0]
    Qbar = float(gn[valid].mean()) if valid.any() else float(d.Q)
    return tau2_s, nu_s, VG_s, Qbar


def repi(tau2_s, VG_s, Qbar):
    """System-weighted pooling. se2 = query-level residual, campaign = between-week variance of a system-machine query mean
    net of se2/Qbar (G2 'campaign component')."""
    t2 = float(np.nanmean(tau2_s)); vg = float(np.nanmean(VG_s))
    se2 = max((t2 - vg) / (1 - 1 / Qbar), 0.0); a = max(vg - se2 / Qbar, 0.0)
    return {"tau2": t2, "VG": vg, "se2": se2, "campaign": a, "Qbar": Qbar}


def hb_gibbs(tau2_s, nu_s, seed=SEED, chains=4, warm=500, draws=1000, alpha=2.0, a0=1.0, b0=1.0):
    """tau2_s ~ InvGamma(alpha=2, beta); beta ~ Gamma(shape a0=1, rate b0=1); data nu_s*that_s/tau2_s ~ chi2(nu_s).
    Systems with nu_s = 0 get the pooled prior given beta. Returns (chains*draws) x S draws of tau2 and split-Rhat of log beta."""
    S = len(tau2_s); th = np.nan_to_num(tau2_s); nu = np.asarray(nu_s, float); out = []; lb = []
    for c in range(chains):
        rng = np.random.default_rng(seed + c); beta = 0.1; keep = []; kb = []
        for it in range(warm + draws):
            tau2 = (beta + nu * th / 2) / rng.gamma(alpha + nu / 2, 1.0)
            beta = rng.gamma(a0 + S * alpha, 1.0 / (b0 + np.sum(1.0 / tau2)))
            if it >= warm:
                keep.append(tau2); kb.append(np.log(beta))
        out.append(np.array(keep)); lb.append(np.array(kb))
    lb = np.array(lb); h = draws // 2; sp = np.concatenate([lb[:, :h], lb[:, h:2 * h]])
    W = sp.var(1, ddof=1).mean(); Bv = h * sp.mean(1).var(ddof=1)
    rhat = float(np.sqrt(((h - 1) / h * W + Bv / h) / W))
    return np.concatenate(out), rhat


def hb_fit(tau2_s, nu_s):
    dr, rh = hb_gibbs(tau2_s, nu_s)
    if not rh < 1.01:
        dr, rh = hb_gibbs(tau2_s, nu_s, draws=4000)
    return dr, rh, bool(rh < 1.01)


def hb_halfwidth(draws, s_idx, nprior, seed=SEED):
    """Symmetric 95% posterior-predictive half-width per (system, n_prior): 0.95 quantile of |N(0, tau2*(1+1/n))| mixed over draws,
    Monte Carlo with 10 normals per draw (seed 20261127+99)."""
    rng = np.random.default_rng(seed + 99); zz = np.abs(rng.standard_normal((draws.shape[0], 10)))
    hw = np.empty(len(s_idx)); cache = {}
    for i, (s, n) in enumerate(zip(s_idx, nprior)):
        k = (int(s), int(n))
        if k not in cache:
            sd = np.sqrt(draws[:, k[0]] * (1 + 1 / k[1]))[:, None]
            cache[k] = float(np.quantile((sd * zz).ravel(), 1 - ALPHA))
        hw[i] = cache[k]
    return hw


def conf_q(scores, unit):
    """Pooled-CDF split conformal: each calibration unit (system-week) has weight 1/(N+1) spread equally over its cells; the test
    unit's 1/(N+1) sits at +inf. Returns (smallest score with cumulative weight >= 0.95, N); inf if N < 19."""
    uu, inv = np.unique(unit, return_inverse=True); N = len(uu)
    if N / (N + 1) < 1 - ALPHA:
        return np.inf, N
    cnt = np.bincount(inv); wts = 1.0 / ((N + 1) * cnt[inv]); o = np.argsort(scores, kind="stable")
    cw = np.cumsum(wts[o]); k = int(np.searchsorted(cw, 1 - ALPHA - 1e-12))
    return float(scores[o][k]), N


def iscore(lo, hi, y):
    return (hi - lo) + 2 / ALPHA * (lo - y) * (y < lo) + 2 / ALPHA * (y - hi) * (y > hi)


def famw(val, s_idx, d):
    """Family-weighted mean. Returns (overall, per-family array with nan for families without rows)."""
    S = len(d.sys); F = len(d.fams)
    sv = np.bincount(s_idx, val, S); sc = np.bincount(s_idx, None, S); has = sc > 0
    smean = sv[has] / sc[has]
    fv = np.bincount(d.sys_fam[has], smean, F); fc = np.bincount(d.sys_fam[has], None, F)
    fm = np.full(F, np.nan); fm[fc > 0] = fv[fc > 0] / fc[fc > 0]
    return float(np.nanmean(fm)), fm


def fam_boot_idx(F, seed=SEED):
    return np.random.default_rng(seed).integers(0, F, (B, F))


def statements_holdout(y, R):
    """T1 data: calibration = weeks < H_s; test = rows in week H_s whose cell has >= 1 calibration week."""
    d = R.d; ps, pc = prior_stats(y, R.cal, R.cell, R.w)
    ctr = np.divide(ps, pc, out=np.zeros_like(ps), where=pc > 0)
    test = R.hold & (pc >= 1)
    tau2_s, nu_s, VG_s, Qbar = tau2_stats(y, R, R.cal); rp = repi(tau2_s, VG_s, Qbar)
    yt = y[test]; ct = ctr[test]; nt = pc[test]; st = R.s[test]
    hw = {"RE-PI": Z * np.sqrt(rp["tau2"] * (1 + 1 / nt))}
    dr, rh, conv = hb_fit(tau2_s, nu_s); hw["HB"] = hb_halfwidth(dr, st, nt)
    cr = R.cal & (pc >= 1)
    sc = np.abs(y[cr] - ctr[cr]) / np.sqrt(1 + 1 / pc[cr])
    q, N = conf_q(sc, R.s[cr] * 100000 + R.w[cr]); hw["CONF"] = q * np.sqrt(1 + 1 / nt)
    res = {}
    for k, h in hw.items():
        lo, hi = ct - h, ct + h
        cov = ((lo <= yt) & (yt <= hi)).astype(float); isc = iscore(lo, hi, yt)
        c, cf = famw(cov, st, d); i_, if_ = famw(isc, st, d)
        res[k] = {"cov": c, "cov_fam": cf, "is": i_, "is_fam": if_, "finite": float(np.isfinite(h).mean())}
    res["_meta"] = {"repi": rp, "hb_rhat": rh, "hb_conv": conv, "conf_units": N, "n_test": int(test.sum())}
    return res, ctr, pc, rp


def eligible(r):
    return bool(0.90 <= r["cov"] <= 0.985 and np.nanpercentile(r["cov_fam"], 10) >= 0.80)


def t1_decide(res, bidx):
    """Pre-registered Jahns et al. ASE 2026 direction: CONF interval score <= HB's by >= 5% with coverage eligibility.
    rd = (IS_HB - IS_CONF) / IS_HB; family bootstrap CI."""
    eC = eligible(res["CONF"]); eH = eligible(res["HB"]) and res["_meta"]["hb_conv"]
    if eC and not eH:
        return "replicates", "eligibility only"
    if eH and not eC:
        return "reverses", "eligibility only"
    if not (eC or eH):
        return "inconclusive", "neither eligible"
    fc, fh = res["CONF"]["is_fam"], res["HB"]["is_fam"]
    rd = (res["HB"]["is"] - res["CONF"]["is"]) / res["HB"]["is"]
    bc = np.nanmean(fc[bidx], 1); bh = np.nanmean(fh[bidx], 1); brd = (bh - bc) / bh
    lo, hi = np.nanpercentile(brd, [2.5, 97.5]); txt = f"rd={rd:.3f} CI[{lo:.3f},{hi:.3f}]"
    if rd >= 0.05 and lo > 0:
        return "replicates", txt
    if rd <= -0.05 and hi < 0:
        return "reverses", txt
    if lo > -0.05 and hi < 0.05:
        return "equivalent", txt
    return "inconclusive", txt


def t2_claims(y, R, ctr, pc, rp):
    """Primary claim unit: geometric-mean claim (mean log time over the 43 queries) per (machine, adjacent pair) in the leaderboard
    view at the end of calibration (each system's latest calibration file on that machine), among systems with a hold-out file on
    that machine. Statement fixed a priori: RE-PI. p = P(hold-out order differs from the leaderboard order)."""
    d = R.d; Q = d.Q; F = d.nf
    yf = y.reshape(F, Q); cf = ctr.reshape(F, Q); nf = pc.reshape(F, Q).max(1)
    gm = yf.mean(1); cgm = cf.mean(1); vg = rp["VG"]
    P, Yv, F1, F2 = [], [], [], []
    for m in range(len(d.mach)):
        ent = []
        for s in range(len(d.sys)):
            sel = (d.f_s == s) & (d.f_m == m)
            cal = np.where(sel & d.f_cal)[0]; hold = np.where(sel & d.f_H)[0]
            if len(cal) and len(hold):
                L = cal[np.argmax(d.f_w[cal])]; h = hold[0]
                ent.append((gm[L], s, cgm[h], nf[h], gm[h]))
        ent.sort()
        for a, b in zip(ent[:-1], ent[1:]):
            sg = 1.0 if a[0] >= b[0] else -1.0
            V = vg * (2 + 1 / a[3] + 1 / b[3])
            P.append(norm.cdf(-sg * (a[2] - b[2]) / np.sqrt(V)))
            Yv.append(float((1.0 if a[4] >= b[4] else -1.0) != sg))
            F1.append(d.sys_fam[a[1]]); F2.append(d.sys_fam[b[1]])
    return np.array(P), np.array(Yv), np.array(F1, int), np.array(F2, int)


def logit_slope_batch(x, yv, W, it=25):
    """Weighted logistic regression yv ~ a + b*x, one fit per weight row of W. Newton steps; slope clipped to [-50, 50]."""
    Bn = W.shape[0]; a = np.zeros(Bn); b = np.ones(Bn)
    for _ in range(it):
        eta = np.clip(a[:, None] + b[:, None] * x[None, :], -30, 30); p = 1 / (1 + np.exp(-eta))
        r = W * (yv[None, :] - p); v = W * p * (1 - p)
        ga = r.sum(1); gb = (r * x).sum(1); haa = v.sum(1) + 1e-9; hab = (v * x).sum(1); hbb = (v * x * x).sum(1) + 1e-9
        det = haa * hbb - hab ** 2; det = np.where(np.abs(det) < 1e-12, 1e-12, det)
        a = np.clip(a + (hbb * ga - hab * gb) / det, -50, 50); b = np.clip(b + (haa * gb - hab * ga) / det, -50, 50)
    return b


def t2_decide(P, Yv, F1, F2, nfam, bidx):
    """'inconclusive' is NOT a non-calibrated outcome. Non-calibrated = over-confident or under-confident."""
    if len(P) < 30:
        return "inconclusive", f"pairs={len(P)}<30"
    pc_ = np.clip(P, 1e-6, 1 - 1e-6); x = np.log(pc_ / (1 - pc_))
    cnt = np.stack([np.bincount(r, minlength=nfam) for r in bidx]).astype(float)
    W = np.where(F1[None, :] == F2[None, :], cnt[:, F1], cnt[:, F1] * cnt[:, F2])
    b0 = logit_slope_batch(x, Yv, np.ones((1, len(x))))[0]; bb = logit_slope_batch(x, Yv, W)
    lo, hi = np.percentile(bb, [2.5, 97.5])
    if lo <= 1 <= hi and lo >= 0.5 and hi <= 2:
        o = "calibrated"
    elif hi < 1:
        o = "over-confident"
    elif lo > 1:
        o = "under-confident"
    else:
        o = "inconclusive"
    return o, f"b={b0:.2f} CI[{lo:.2f},{hi:.2f}] pairs={len(P)} reversals={int(Yv.sum())}"


def t3(y, R):
    """RE-PI refit on pre-cut rows only; primary test = post-cut rows INCLUDING H_s weeks (disclosed overlap with T1/T2, M5) whose cell
    has >= 1 pre-cut week; secondary (descriptive) = post-cut rows excluding H_s weeks. Family-weighted coverage; transfers iff >= 0.90."""
    d = R.d; ps, pc = prior_stats(y, R.pre, R.cell, R.w)
    tau2_s, nu_s, VG_s, Qbar = tau2_stats(y, R, R.pre); rp = repi(tau2_s, VG_s, Qbar)
    out = {}
    for lab, tm in (("primary", ~R.pre & (pc >= 1)), ("excl_H", ~R.pre & ~R.hold & (pc >= 1))):
        if tm.sum() == 0:
            out[lab] = (float("nan"), "not evaluable"); continue
        ctr = ps[tm] / pc[tm]; h = Z * np.sqrt(rp["tau2"] * (1 + 1 / pc[tm]))
        cov = (np.abs(y[tm] - ctr) <= h).astype(float); c, _ = famw(cov, R.s[tm], d)
        out[lab] = (c, "transfers" if c >= 0.90 else "breaks")
    return out
