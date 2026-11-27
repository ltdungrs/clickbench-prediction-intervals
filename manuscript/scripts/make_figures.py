"""Draw every manuscript figure from generated/numbers.json and generated/cov_fam.json (both produced by derive_numbers.py from
the committed run outputs). Writes figures/*.pdf (used by LaTeX) and figures/*.png (150 dpi preview). No value is typed here
except pre-registered thresholds (0.90, 0.985, 0.80, 1)."""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

MS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N = json.load(open(os.path.join(MS, "generated", "numbers.json")))
CF = json.load(open(os.path.join(MS, "generated", "cov_fam.json")))
COL = {"CONF": "#257de0", "HB": "#f47230", "RE-PI": "#00b894"}
MK = {"CONF": "o", "HB": "s", "RE-PI": "D"}
INK, INK2, GRID = "#191919", "#666666", "#e3e3e3"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": INK2, "axes.labelcolor": INK,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "pdf.fonttype": 42, "figure.dpi": 150})
METH = ["CONF", "HB", "RE-PI"]; KEY = {"CONF": "Conf", "HB": "Hb", "RE-PI": "Repi"}


def save(fig, name):
    fig.savefig(os.path.join(MS, "figures", name + ".pdf"), bbox_inches="tight", metadata={"Title": None, "Author": None, "Creator": None, "Producer": None})
    fig.savefig(os.path.join(MS, "figures", name + ".png"), bbox_inches="tight", dpi=150)
    plt.close(fig)


def fig_t1():
    fig, ax = plt.subplots(1, 2, figsize=(7.0, 2.6), gridspec_kw={"width_ratios": [1, 1.35]})
    a = ax[0]; a.axvspan(0.90, 0.985, color=GRID, zorder=0, label="eligibility band")
    for i, m in enumerate(METH):
        v = N[KEY[m] + "Cov"]; a.plot([v], [i], MK[m], color=COL[m], ms=8, mec="white", mew=1.2, zorder=3)
        a.annotate(f"{v:.3f}", (v, i), xytext=(0, 8), textcoords="offset points", ha="center", color=INK, fontsize=7)
    a.axvline(0.95, color=INK2, lw=0.8, ls=":")
    a.set_yticks(range(3)); a.set_yticklabels(METH); a.set_ylim(-0.6, 2.6); a.invert_yaxis()
    a.set_xlim(0.78, 1.0); a.set_xlabel("family-weighted coverage (nominal 0.95)")
    a.set_title("(a) marginal coverage, hold-out week", fontsize=8, loc="left", color=INK)
    a.text(0.9425, 2.5, "[0.90, 0.985]", ha="center", va="bottom", fontsize=6.5, color=INK2)
    b = ax[1]; b.axvline(0.80, color=INK2, lw=0.8, ls="--"); b.text(0.795, -0.55, "0.80", ha="right", fontsize=6.5, color=INK2)
    rng = np.random.default_rng(1)
    for i, m in enumerate(METH):
        v = np.array([x for x in CF["cov_fam"][m] if x is not None])
        jit = rng.uniform(-0.18, 0.18, len(v))
        b.scatter(v, i + jit, s=22, marker=MK[m], color=COL[m], edgecolor="white", linewidth=0.8, zorder=3)
        p = N[KEY[m] + "Pten"]; b.plot([p, p], [i - 0.32, i + 0.32], color=INK, lw=1.6, zorder=4)
        b.annotate(f"p10 {p:.3f}", (p, i - 0.32), xytext=(0, 2), textcoords="offset points", ha="center", va="bottom", fontsize=6.5, color=INK)
    b.set_yticks(range(3)); b.set_yticklabels(METH); b.set_ylim(-0.7, 2.6); b.invert_yaxis()
    b.set_xlabel("per-family coverage (one point per engine family)")
    b.set_title("(b) per-family coverage and 10th percentile", fontsize=8, loc="left", color=INK)
    b.grid(axis="x", color=GRID, lw=0.6); b.set_axisbelow(True)
    fig.tight_layout(); save(fig, "fig_t1_coverage")


def fig_t3_t2():
    fig, ax = plt.subplots(1, 2, figsize=(7.0, 2.2))
    a = ax[0]; lab = ["primary\n(incl. $H_s$ weeks)", "excl. $H_s$\n(descriptive)"]
    vals = [N["TThreePrim"], N["TThreeExcl"]]
    a.barh([0, 1], vals, height=0.45, color=COL["RE-PI"], edgecolor="white", linewidth=2)
    for i, v in enumerate(vals):
        a.text(v - 0.004, i, f"{v:.3f}", va="center", ha="right", color="white", fontsize=7.5, fontweight="bold")
    a.axvline(0.90, color=INK, lw=1.0, ls="--"); a.text(0.902, 1.42, "transfers iff $\\geq$ 0.90", fontsize=6.5, color=INK2)
    a.set_yticks([0, 1]); a.set_yticklabels(lab); a.invert_yaxis(); a.set_xlim(0.75, 0.95); a.set_ylim(1.6, -0.5)
    a.set_xlabel("family-weighted coverage after the cut"); a.set_title("(a) T3: RE-PI refit on pre-cut files", fontsize=8, loc="left", color=INK)
    b = ax[1]; r, lo, hi = N["TwoR"], N["TwoRLo"], N["TwoRHi"]
    b.axvline(1.0, color=INK2, lw=0.8, ls=":"); b.text(1.01, 0.42, "r = 1", fontsize=6.5, color=INK2)
    b.plot([lo, hi], [0, 0], color=INK, lw=1.6); b.plot([r], [0], "o", color=COL["RE-PI"], ms=8, mec="white", mew=1.2)
    b.annotate(f"r = {r:.3f}  [{lo:.3f}, {hi:.3f}]", (r, 0), xytext=(0, 9), textcoords="offset points", ha="center", fontsize=7, color=INK)
    b.set_yticks([]); b.set_ylim(-0.6, 0.6); b.set_xlim(0.3, 1.4); b.spines["left"].set_visible(False)
    b.set_xlabel("median|z| / 0.6745 with family-bootstrap 95% CI")
    b.set_title("(b) T2 scale ratio, descriptive (no label)", fontsize=8, loc="left", color=INK)
    fig.tight_layout(); save(fig, "fig_t3_t2")


def fig_synth():
    fig, a = plt.subplots(figsize=(5.2, 2.0))
    rows = [(f"pilot design ({N['SynPairsPilot']} pairs)", N["SynCalPilot"], N["SynNonCalPilot"]),
            (f"sealed design ({N['SynPairsSealed']} pairs)", N["SynCalSealed"], N["SynNonCalSealed"])]
    hgt = 0.34
    for i, (lab, c, nc) in enumerate(rows):
        for j, (v, col, nm) in enumerate(((c, "#257de0", "'calibrated' outcome"), (nc, "#f47230", "non-calibrated outcome"))):
            yy = i + (j - 0.5) * hgt
            a.barh(yy, v, height=hgt, color=col, edgecolor="white", linewidth=1.5, label=nm if i == 0 else None)
            a.text(v + 0.006, yy, f"{v:.3f}", va="center", fontsize=7, color=INK)
    a.axvline(0.10, color=INK, lw=0.9, ls="--"); a.text(0.102, 1.62, "required 0.10", fontsize=6.5, color=INK2)
    a.set_yticks([0, 1]); a.set_yticklabels([r[0] for r in rows]); a.set_ylim(1.7, -0.6); a.set_xlim(0, 0.32)
    a.set_xlabel("share of synthetic replicates, pooled scenarios S0-S4")
    a.legend(ncol=2, fontsize=6.5, frameon=False, loc="lower center", bbox_to_anchor=(0.4, 1.0))
    fig.tight_layout(); save(fig, "fig_synthetic_t2")


if __name__ == "__main__":
    os.makedirs(os.path.join(MS, "figures"), exist_ok=True)
    fig_t1(); fig_t3_t2(); fig_synth(); print("figures written")
