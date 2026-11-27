# H08 r5d — deviation D1: P0 step-0 lineage corrections, design redrawn (worker, 2026-11-27)

Pre-registered procedure followed (plan_H08_round5d.md §3 Step 0; prereg_r5d.json run.step0). No result value was read
before or during this step (only README.md / template.json / install of each system at ClickBench 8efccc91, and the
tree listing, whose bytes match r5: sha256 dc2ab63d...ef708).

## Corrections (detail + quotes in step0_lineage.json)
├── hardcharger: engine hardcharger -> duckdb (README: "a fork derived from DuckDB 2.0.1"). Moves it from a pilot family to a sealed family.
├── ursa: engine ursa -> clickhouse (README: "a research project based on ClickHouse").
└── ravel: engine ravel -> datafusion_spark (README q28 note states the engine's length() follows DataFusion semantics;
    indirect, merged under the map's own "conservative: merge when plausible" rule). Producer may overrule.

## Redraw
├── Corrected map (new file, frozen 00_meta/engine_map_r5.json NOT edited): design_step0/engine_map_r5d_step0.json
├── Command (from evidence/r5d_2026-11-27): python -I ../r5b_2026-11-27/design_r5b.py raw/tree.json design_step0/engine_map_r5d_step0.json design_step0
│   (design_r5b.py unchanged, sha256 5c40e2cb..., same seed 20261127); stdout in design_step0/design_step0_stdout.txt
├── Families 28 -> 25; the seeded 30% family draw therefore selects a different pilot set:
│   pilot 24 systems / 8 families / 828 kept files (was 19 / 8 / 618); sealed 46 / 17 / 1344 (was 51 / 20 / 1554).
└── Driver run with --design design_step0/pilot_design_r5b.json (the driver prints DEVIATION and accepts the new listing).

## Open point for the producer (not changed by the worker)
G0 is frozen as ">= 17 of 19 pilot systems"; run_r5d.py tests the absolute count >= 17. The redrawn pilot has 24 systems,
so the driver's G0 test is the absolute 17, not the proportional ceil(17/19*24) = 22. The worker does not change the code;
s4_G0.json reports systems_with_crossed_block so both readings can be evaluated.
The later sealed run must pass --design design_step0/sealed_design_r5b.json (driver default is the r5b sealed design).

## Producer notes appended 2026-11-27 (research-producer; investor audit fix F3; text above unchanged)
├── G0 bar: the driver applied the absolute reading (>= 17 systems). run/pilot/s4_G0.json: systems_with_crossed_block 24 of 24,
│   parse_ok_share 1.0, systems_lost []. The proportional reading would be ceil(17/19*24) = 22 (python). 24 clears both, so the
│   choice is moot for this decision. It is recorded here; the frozen threshold text is not edited.
├── Wording correction: "No result value was read" above should read "No archive result file (<system>/results/*.json) was read
│   before or during step 0". The step-0 READMEs themselves contain vendor-reported timing figures (e.g. ravel README: "on the same
│   instance the two versions' hot totals are equal (16.1 s)"). Reading the READMEs was required by the plan; none of those figures
│   enters a gate, the loader, or any T1/T2/T3 computation.
└── Auditor exposure of sealed systems: the investor's sensitivity run (investor_H08_pilot_audit_2026-11-27.md §2, third row)
    recomputed the ORIGINAL r5b pilot gates, whose pooled aggregates include hardcharger, particledb and siglens, which are now in
    design_step0/sealed_design_r5b.json (checked: in sealed, not in pilot). What was seen: pooled gate aggregates only (G0 count
    18/19, campaign component 0.287 [0.079, 1.636], sigma_try 0.119, finite share, 103 pairs, G1 11); no coverage, interval
    score, rd, T1/T2/T3 quantity or per-system value; nothing written to the repo.
    Does it matter for T1/T3? Not for the decision, for this reason: every T1/T3 rule, threshold, seed, method and the sealed
    design were frozen before any data (prereg_r5d 009bd239..., code hashes, design 741f3985...), so there is no remaining analyst
    choice that this exposure could steer. Honest residual: the campaign component is the same variance quantity RE-PI uses to
    set interval width, so a pooled 19-system value that includes 3 sealed systems is weakly informative about sealed-set
    interval width. It cannot change an outcome without a rule change, and none is allowed. The paper discloses it in threats to
    validity (sealing) next to D1.
