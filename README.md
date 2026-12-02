# Do published database benchmark timings predict the next submission?

Code, pre-registration files and run outputs for the manuscript
**"Do published database benchmark timings predict the next submission? A pre-registered evaluation of prediction intervals on the ClickBench result archive"**
by Dung Le Trung, Dat Lam Quoc, Truong Nguyen Xuan, Quang Le Nhut Thanh, Trung Lam Van and Loi Truong Nguyen Thang
(FPT School of Business and Technology (FSB), FPT University, Ho Chi Minh City, Vietnam). Under review.

## What is here

| Path | Content |
|---|---|
| `00_meta/prereg_r5*.json` | Pre-registration files, in the order they were frozen (r5, r5b, r5c, r5d). r5d is the plan that was run. |
| `00_meta/engine_map_r5.json` | Engine-family map used for the design. |
| `00_meta/sealed_release.json` | Frozen release for the sealed (hold-out) run. |
| `evidence/r5b_2026-11-27/`, `evidence/r5c_2026-11-27/` | Synthetic power checks (design-stage, no archive data). |
| `evidence/r5d_2026-11-27/run_r5d.py` | Driver for the pilot and sealed runs. |
| `evidence/r5d_2026-11-27/design_step0/` | Step-0 lineage redraw of the design (deviation D1, disclosed in the paper). |
| `evidence/r5d_2026-11-27/run/pilot/`, `run/sealed/` | Run outputs (gate results, T1/T2/T3 results). |
| `evidence/r5d_2026-11-27/raw_clickbench*_SHA256SUMS.txt` | Hashes of every downloaded archive file. |
| `manuscript/scripts/` | Scripts that derive every number, table and figure in the paper from the run outputs. |
| `manuscript/generated/`, `tables/`, `figures/` | Generated numbers, tables and figures. |
| `SHA256SUMS.txt` | Hashes of every file in this release. |

## Data

Raw ClickBench result files are **not** redistributed here. They are fetched by `run_r5d.py` from the
pinned upstream commit `8efccc91` of https://github.com/ClickHouse/ClickBench and checked against
`raw_clickbench*_SHA256SUMS.txt`. The db-benchmark file is pinned at commit `2f05a6fc`.

## Reproduce

Python 3.11+, NumPy. From the repository root:

```
python -I evidence/r5d_2026-11-27/run_r5d.py --h08 . --phase pilot --expect-prereg <sha256 of 00_meta/prereg_r5d.json>
python -I evidence/r5d_2026-11-27/run_r5d.py --h08 . --phase sealed --expect-prereg <sha256 of 00_meta/prereg_r5d.json> --design evidence/r5d_2026-11-27/design_step0/sealed_design_r5b.json --release 00_meta/sealed_release.json
```

Both commands resume from checkpoints if interrupted. The driver refuses to run if the pre-registration hash differs.
Seed: 20261127.

## Licence

Source code: MIT (see `LICENSE`). Run outputs and derived tables are derived from the ClickBench archive and are
distributed under CC BY-NC-SA 4.0, as is the upstream data.

## EMSE version (tag `v1.1.0-emse`)

`manuscript_emse/` holds the version submitted to *Empirical Software Engineering* (retitled "How far can published benchmark
timings be trusted? A pre-registered empirical study of prediction intervals on the ClickBench result archive"). Data, confirmatory
numbers and tables are unchanged: `manuscript_emse/generated/numbers.*` and `tables/tab_{data,pilot,t1,t2}.tex` are byte-identical
to `manuscript/`.

- `manuscript_emse/scripts/explore.py` writes the **exploratory, not pre-registered** subgroup analyses (defined 2026-12-02, after
  the confirmatory results were known) to `generated/explore.{json,tex}` and `tables/tab_explore.tex`; see
  `manuscript_emse/EXPLORATORY_LOG.md`. It needs the raw ClickBench files fetched by the driver into
  `evidence/r5d_2026-11-27/raw/clickbench` and refuses to run if the frozen loader/core/design hashes differ.
- `manuscript_emse/scripts/find_refs.py` and `verify_refs.py` build the bibliography from Crossref/OpenAlex/arXiv responses;
  `generated/refs_candidates_log.txt` lists every match (fetched abstracts are kept privately, not redistributed).
- `python -I manuscript_emse/build.py` regenerates numbers, exploratory outputs, figures, tables and the PDF (needs pdflatex/bibtex).
Licences as above: code MIT; derived data, outputs and generated tables CC BY-NC-SA 4.0.
