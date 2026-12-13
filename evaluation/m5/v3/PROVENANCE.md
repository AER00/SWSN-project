# M5 protocol v3 — result provenance

This directory holds the corrected M5 grid required by the
[M5 finish plan](../../../docs/M5-finish-plan.md). It replaces the v2 release candidate as the
source of every M5 number in the report, deck and `docs/m5.md`. The v2 release-candidate
manifests are preserved unchanged in [`../release_candidate/`](../release_candidate/).

## What was run

| Item | Value |
| --- | --- |
| Protocol | [`evaluation/m5/protocol.yaml`](../protocol.yaml), version 3, SHA-256 `cd789768fde2d5df44ee23e623f5af288cfa44d32a702a74bfaef72efd6abfca` (LF) |
| Superseded protocol | [`protocol_v2.yaml`](../protocol_v2.yaml), SHA-256 `7b03b520…7d7a` (LF); the v2 manifests record `ae4e8eb1…8700`, the same text with CRLF endings |
| Code | commit `cc33f4fb68ba230d4778b0f86e04e6faa01534b0`, clean tree (`dirty: false` in all ten manifests) |
| Registry / ladder / lockfile | `d39af8da…4d889` / `9429a9b0…0f0d3` / `uv.lock` `a2895a1e…db725` |
| Data | `uv run --locked python -m swsn.download --offline --only olist instacart` verified both admitted datasets against the registry checksums |
| Environment | Python 3.13.15, macOS 26.6.2 arm64; valentine 1.1.0, pandas 3.1.0, rapidfuzz 3.14.6, PyYAML 6.0.3 (per-seed manifests list the rest) |
| Runtime | about 3.3 minutes per seed, 33 minutes for ten seeds |

```bash
uv run --locked python -m swsn.m5 --out evaluation/m5/v3 grid
uv run --locked python -m swsn.m5 --out evaluation/m5/v3 verify
uv run --locked python -m swsn.m5 --out evaluation/m5/v3 parity
uv run --locked python -m swsn.m5 --out evaluation/m5/v3 summarize
uv run --locked python -m swsn.m5_report && uv run --locked python -m swsn.m5_deck
```

## Outcome

| Check | Result | File |
| --- | --- | --- |
| Grid completeness | 9,600 of 9,600 keys (10 seeds × 12 pairs × 5 levels × 8 matchers × 2 modes); 0 missing, 0 extra, 0 duplicate; one protocol hash matching the file | [`grid_check.csv`](grid_check.csv) |
| Run outcomes | 9,600 successful, 0 failed. Recovery@1: 0 ineligible runs (no target with fewer than two columns). Recovery@3: 2,400 runs flagged degenerate (`instacart_products__aisles`, `instacart_products__departments`, `olist_products__translation`, three or fewer target columns). 2,120 runs have at least one ambiguous ground-truth source after L1 renames, counted in `n_gt_ambiguous` | `runs/seed=*/results_*.csv` (untracked), [`denominators.csv`](denominators.csv) |
| Ranked predictions | 49,201 rows across both modes and ten seeds | `runs/seed=*/predictions_*.csv` (untracked) |
| COMA parity | 1,200 of 1,200 control runs identical to Valentine COMA: same status, same ranked rows in the same order (3,619 per matcher), max score difference 0, equal results | [`coma_parity_check.csv`](coma_parity_check.csv) |
| Reproduction of v2 | the seven unchanged matchers reproduce the v2 release candidate: `m5_recovery.svg` rebuilt from v3 has the same 28 path data as the committed v2 figure (commit `9488f58`) | — |
| Headline index | every number in the report and deck with source CSV, row selector and denominator | [`headline_evidence.csv`](headline_evidence.csv) |
| Tests and lint | `uv run --locked pytest`: all pass; `make lint`: clean | — |

## Prior evidence: the v2 control

[`historical_v2_control/`](historical_v2_control/) re-runs the v2 all-off variant
(`normalised_coma_jaccard_no_cleanup`) beside full NormalisedComa on the same seeds, with a
supplementary protocol that is not part of the v3 grid. Its full NormalisedComa rows equal the
v3 grid's exactly. Cumulative L2: old control .461 (full minus control +3.5pp, 5/4/1 seeds),
new control .490 (+0.6pp, 7/0/3). Cumulative L4: .435 (+6.4pp) against .462 (+3.6pp).

## Diagnostics

[`diagnostics/`](diagnostics/), seed 42, run from commit `ea0f0ad` (clean); the two translation controls were run with the order-invariance control added in the following commit:

- L4 audit: only `category_recode` changes cells (4 columns, 20,000 cells); 9 of 18
  correspondences below 0.5 overlap at L4, all 9 already below at L3, 0 newly below, 6
  unmeasurable.
- DistributionBased at L0: 12 attempted, 9 succeeded, 3 `PulpSolverError`
  (`olist_orders__payments`, `__items`, `__customers`); valentine 1.1.0, PuLP 4.2.0, cbcbox 2.929.
- Translation, 71 labels, E5 revision `614241f6…`: exact 7, RapidFuzz 41, E5 60 top-1.
  Order-invariance (shuffle seed 42): identical ranks and scores for all 71 queries.
  Mapping-destroyed (shuffle seed 42): E5 0 of 71.
- Column follow-up: EN category rank 2 at L0 and rank 3 at cumulative L2 under both matchers;
  distractor semantic score 0.85 against 0.91 for the true category.

## Still open

- Independent human review of matcher parity, denominators, headline values and limitations
  (finish plan; GitHub #20). These checks were run by the code above, not yet by a second
  person.
- Submission receipt and submitted revision (GitHub #38).
