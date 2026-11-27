# -*- coding: utf-8 -*-
"""H08 r5b: pilot and sealed DESIGNS (cell pattern only) from the ClickBench file LISTING (tree.json, sha256 dc2ab63d...).
No result value is read. Usage: python design_r5b.py tree.json engine_map_r5.json out_dir
Rules frozen in prereg_r5b.json: EC2 labels only; week W=7 from 2024-01-01; tie rule = keep the LATEST dated file per
(system, machine, week), earlier ones excluded from every analysis; H_s = system's last multi-machine week; calibration =
weeks < H_s; RQ4 cut week = week of 2026-06-30 (files dated <= 20260630 are pre-cut); T3 test = post-cut files with week != H_s."""
import json, re, sys, collections, random, datetime, itertools
js = json.load(open(sys.argv[1])); emap = json.load(open(sys.argv[2], encoding="utf-8")); out = sys.argv[3]
size = {e["path"]: e.get("size", 0) for e in js["tree"] if e["type"] == "blob"}
pat = re.compile(r"^([^/]+)/results/(\d{8})/([^/]+)\.json$"); ec2 = re.compile(r"^[a-z]+\d+[a-z]*\.[a-z0-9-]+$")
rows = [m.groups() for p in size if (m := pat.match(p))]
rows = [g for g in rows if ec2.match(g[2]) and not g[2].startswith(("aws.", "gcp.", "azure."))]
def wk(d): return (datetime.date(int(d[:4]), int(d[4:6]), int(d[6:])) - datetime.date(2024, 1, 1)).days // 7
cells = collections.defaultdict(set)
for s, d, m in rows: cells[s].add((wk(d), m))
def ok(s):
    byw = collections.defaultdict(set)
    for w, m in cells[s]: byw[w].add(m)
    multi = sorted(w for w, ms in byw.items() if len(ms) >= 2)
    return len(multi) >= 2 and any(len(byw[w] & byw[multi[-1]]) >= 2 for w in multi[:-1])
elig = sorted(s for s in cells if ok(s))
prod = {s: emap["systems"][s]["product"] for s in elig}; eng = {s: emap["systems"][s]["engine"] for s in elig}
random.seed(20261127); byprod = collections.defaultdict(list)
for s in elig: byprod[prod[s]].append(s)
capped = sorted(x for p in sorted(byprod) for x in (sorted(byprod[p]) if len(byprod[p]) <= 2 else sorted(random.sample(sorted(byprod[p]), 2))))
fams = sorted({eng[s] for s in capped}); random.seed(20261127); pf = set(random.sample(fams, round(0.3 * len(fams))))
CUT = "20260630"; cutw = wk(CUT)
for lab, S in (("pilot", [s for s in capped if eng[s] in pf]), ("sealed", [s for s in capped if eng[s] not in pf])):
    keep = {}; ties = 0
    for s, d, m in sorted(rows):
        if s not in S: continue
        k = (s, m, wk(d))
        if k in keep: ties += 1
        keep[k] = d                      # sorted by date ascending -> latest date wins
    H = {}
    for s in S:
        byw = collections.defaultdict(set)
        for (ss, m, w) in keep:
            if ss == s: byw[w].add(m)
        H[s] = max(w for w, ms in byw.items() if len(ms) >= 2)
    recs = [{"system": s, "family": eng[s], "machine": m, "week": w, "date": d} for (s, m, w), d in sorted(keep.items())]
    json.dump({"set": lab, "cut_week": cutw, "cut_date": CUT, "H": H, "files": recs}, open(f"{out}/{lab}_design_r5b.json", "w", newline=chr(10)), indent=0)
    units = collections.Counter(); fam_units = collections.Counter()
    for s in S:
        seen = set()
        for w in sorted({w for (ss, m, w) in keep if ss == s}):
            if w >= H[s]: break
            ms = {m for (ss, m, ww) in keep if ss == s and ww == w}
            if ms & seen: units[s] += 1; fam_units[eng[s]] += 1
            seen |= ms
    lead = 0
    for m in sorted({m for (s, m, w) in keep}):
        ss = [s for s in S if any(k[0] == s and k[1] == m and k[2] < H[s] for k in keep) and (s, m, H[s]) in keep]
        lead += max(len(ss) - 1, 0)
    t3 = []
    for s in S:
        pre_m = {m for (ss, m, w), d in keep.items() if ss == s and d <= CUT}
        post_m = {m for (ss, m, w), d in keep.items() if ss == s and d > CUT and w != H[s]}
        if len(pre_m & post_m) >= 2: t3.append(s)
    h_post = sum(1 for s in S if any(d > CUT for (ss, m, w), d in keep.items() if ss == s and w == H[s]))
    print(f"[{lab}] systems {len(S)} families {len({eng[s] for s in S})} | files kept {len(recs)} | same-week ties dropped {ties}")
    print(f"[{lab}] CONF calibration units (system-weeks before H_s with >=1 cell having a prior week): {sum(units.values())}")
    print(f"[{lab}] CONF units per family: {sorted(fam_units.items(), key=lambda x: -x[1])}")
    print(f"[{lab}] T2 adjacent leaderboard pairs (geometric-mean claim per machine x pair): {lead}")
    print(f"[{lab}] systems whose hold-out week H_s is after the cut: {h_post}")
    print(f"[{lab}] G1/T3 usable systems (post-cut, non-H_s files on >=2 machine labels also present pre-cut): {len(t3)} {t3}")
