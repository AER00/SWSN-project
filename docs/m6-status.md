# Milestone 6 evidence and review

The candidate uses [protocol v3](../evaluation/m5/protocol.yaml) and the [checked-in M5 archive](../evaluation/m5/v3/PROVENANCE.md) as its provisional reference. GitHub #20, #21 and #38 were open without comments on 13 December 2026. Ashley owns confirmation of the actual submitted M5 revision, receipt, course feedback, submission format and defence slot. The working scope is the existing benchmark and its diagnostics. The third dataset, second mapping, specificity experiment and broader hardening await the team's scope decision. [M5 review](https://github.com/AER00/SWSN-project/issues/20) · [M5 handoff](https://github.com/AER00/SWSN-project/issues/38) · [M6 scope](https://github.com/AER00/SWSN-project/issues/21)

| Carryover | Owner and reviewer | Acceptance evidence |
| --- | --- | --- |
| M5 submission and feedback | Ashley, with Paweł as backup | Record the sent revision, receipt and course feedback. Reconcile any difference against the archive before approving freeze. |
| Core rerun | Laskowski, with Paweł reviewing | Check key coverage, archive reconciliation, sampling, denominators, COMA parity and diagnostic differences. |
| Diagnostic split correction | Górniak, with Laskowski reviewing | Inspect prior/train results with nonempty independently sampled inputs. |
| Figures and claims | Górniak, with Laskowski reviewing | Review the evidence index against the report and deck, then record the accepted revision. |
| Report and course requirements | Paweł, with Ashley reviewing | Verify final formats, evidence, pagination, figures and citations. |
| Defence and submission | Ashley and Górniak, with all four presenting | Confirm airtime, rehearse and test the offline copies on the intended hardware. Record the submitted revision, receipt and recipient access. |

The clean rerun completed all 9,600 keys without errors, and all 1,200 COMA parity checks passed. The reconciliation passed 39 checks, including ranked-output counts, dataset weighting inputs and the diagnostics. The corrected candidate passed 199 tests and lint. [Comparison](../evaluation/m6/comparison.json) · [Rerun provenance](../evaluation/m6/README.md)

## Correction to the seed-42 diagnostics

The M5 L4 audit and DistributionBased diagnostic used a shared join for the disjoint Instacart prior/train order slices, producing zero target rows. The core benchmark already sampled the two sides independently. M6 applies that sampling policy in both diagnostics. At seed 42 the corrected split has 50,920 source rows, 53,018 target rows and zero overlapping order IDs.

| Measurement | M5 audit | M6 correction |
| --- | ---: | ---: |
| DistributionBased Recovery@1 on prior/train (two documented positives) | 0/2 with an empty target | 1/2 |
| DistributionBased returned output without exception at L0 | 9/12 pairs | 9/12 pairs |
| L4 correspondences newly below 0.5 overlap | 0/18 (12 measurable) | 0/18 (12 measurable) |

The corrected audit reproduces all 18 overlap rows and the operator totals. The same three Olist pairs still produce a solver error. [M5 diagnostics](../evaluation/m5/v3/diagnostics/) · [M6 diagnostics](../evaluation/m6/diagnostics/) · [Regression test](../tests/test_l4audit.py)

## Reproduce the candidate

Start at the repository root in a fresh checkout. Install [uv](https://docs.astral.sh/uv/) and use Python 3.13 as recorded in [.python-version](../.python-version). The NLTK target fetches four language resources that Valentine needs. If data are already present, run the downloader offline. Otherwise fetch the two admitted datasets using the [dataset setup](../data/README.md) before verification.

```bash
uv sync --locked
make nltk
uv run --locked python -m swsn.download --offline --only olist instacart
uv run --locked pytest
make lint
m6_results=$(mktemp -d)
uv run --locked python -m swsn.m5 --out "$m6_results" grid --seeds 42
uv run --locked python -m swsn.m5 --out "$m6_results" summarize --allow-incomplete
uv run --locked python -m swsn.m5 --out "$m6_results" grid
uv run --locked python -m swsn.m5 --out "$m6_results" verify
uv run --locked python -m swsn.m5 --out "$m6_results" parity
uv run --locked python -m swsn.m5 --out "$m6_results" summarize
```

```bash
m6_diagnostics="$m6_results/diagnostics"
uv run --locked python -m swsn.l4audit --out "$m6_diagnostics"
uv run --locked python -m swsn.distribution_repro --out "$m6_diagnostics"
uv run --locked --extra embedding python -m swsn.translation --out "$m6_diagnostics"
uv run --locked --extra embedding python -m swsn.translation --out "$m6_diagnostics" \
  --shuffle-seed 42 --control order_invariance
uv run --locked --extra embedding python -m swsn.translation --out "$m6_diagnostics" \
  --shuffle-seed 42 --control mapping_destroyed
uv run --locked --extra embedding python -m swsn.semantic_case --out "$m6_diagnostics"
uv run --locked python -m swsn.m6_review --rerun "$m6_results"
```

The E5 commands use `intfloat/multilingual-e5-small` at revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`. Set `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1` when that snapshot is cached. The reconciliation uses an absolute tolerance of 10⁻¹² for numeric summaries and 10⁻⁶ for E5 scores. Labels, ranks, flags and counts must agree. Elapsed time and local solver executable paths are machine-dependent and excluded. Full predictions and run results regenerate in `$m6_results/runs/`. The M5 archive tracks per-seed manifests and summaries. Its per-seed run and prediction CSVs are unavailable for a direct row-by-row historical diff.

## Evidence index

| Report and slide location | Measurement and denominator | Source |
| --- | --- | --- |
| Report Figure 0 and slide 2 | Dataset versions and hashes, 12 pairs, ten seeds, five levels, eight configurations and two modes | [Registry](../data/datasets.yaml), [protocol](../evaluation/m5/protocol.yaml), [ladder](../corruption/ladder.yaml), [grid checks](../evaluation/m5/v3/grid_check.csv) |
| Report Figure 1, Table 1 and slide 3 | Pair-weighted Recovery@1 by matcher, mode and level. Mean and observed minimum–maximum over ten seeds with 12 pairs per seed | [Matcher summary](../evaluation/m5/v3/summary_by_matcher.csv) |
| Report Table 2 and slide 4 | Cumulative differences in percentage points, full minus comparator. Equal weight per pair or per correspondence, 12 pairs and 18 correspondences per seed | [Paired differences](../evaluation/m5/v3/paired_differences.csv) |
| Report dataset slice and slide 4 | Cumulative L2, ten seeds. Olist has eight pairs and 13 correspondences per seed. Instacart has four pairs and five correspondences per seed | [Dataset and seed breakdown](../evaluation/m6/dataset_l2.csv) |
| Report §6 and slide 7 | Exploratory duplicate-header sensitivity at cumulative L2. Compare 120 pair-seed cases (180 positives) with the 67 cases having no ambiguous positives (87 positives). Both weighting rules average the seed-level differences over the same ten seeds. | [Header sensitivity CSV](../evaluation/m6/header_sensitivity.csv) |
| Report Figure 2 and slide 5 | Cumulative L2, full minus each leave-one-out variant. The report plots ten dots per affected pair. The slide counts the seeds where enabling numeric cleanup helps or hurts for each affected pair. The overall mean uses all 120 pair-seed cases. | [Ablation means](../evaluation/m5/v3/paired_differences.csv), [figure extraction](../src/swsn/m5_report.py) |
| Report §6 and slides 5, 10 | COMA-parity by seed, pair, mode and level. Ranked pair identity, ordering, scores and run results across 1,200 control keys | [Parity rows](../evaluation/m5/v3/coma_parity_check.csv), [historical v2 control](../evaluation/m5/v3/historical_v2_control/) |
| Report §6, Table 3 and slide 9 notes | L2 strata with 11 S1, 6 S2 and 1 S3 per seed. Raw secondary metrics and separate greedy one-to-one assignment | [Strata](../evaluation/m5/v3/strata.csv), [denominators](../evaluation/m5/v3/denominators.csv), [secondary metrics](../evaluation/m5/v3/secondary_metrics.csv), [one-to-one metrics](../evaluation/m5/v3/one_to_one_metrics.csv) |
| Report §6, Table 3 and slide 6 | Three methods and two shuffle controls, 71 label queries each. Separate seed-42 ranked column case at L0 and cumulative L2 | [Translation summaries and column ranks](../evaluation/m5/v3/diagnostics/) |
| Report §6 and slide 11 | L4 operator effects and L3/L4 overlap on 18 correspondences at seed 42. DistributionBased outcomes for 12 L0 pairs at seed 42 | [Corrected diagnostics](../evaluation/m6/diagnostics/) |

The [M5 headline ledger](../evaluation/m5/v3/headline_evidence.csv) includes exact source row selectors for the archived v3 tables. The [M6 provenance record](../evaluation/m6/README.md) records the source revision, environment and input hashes.

## Review and release

- [Editable report](../reports/m6/report.html) and [report PDF](../reports/m6/report.pdf)
- [PowerPoint with speaker notes](../reports/m6/deck.pptx) and [offline slide PDF](../reports/m6/deck.pdf)
- [Defence notes, handoffs and fallback](m6-defence.md)

Regenerate the two plots and decks from the reconciled run. Use Chrome with a temporary profile to print the editable report and generated slide HTML to their respective PDFs.

```bash
uv run --locked python -m swsn.m6_deck --results "$m6_results" \
  --print-source "$m6_results/slides.html"
chrome --headless --disable-gpu --user-data-dir="$m6_results/chrome" \
  --no-pdf-header-footer --print-to-pdf="$PWD/reports/m6/report.pdf" \
  "file://$PWD/reports/m6/report.html"
chrome --headless --disable-gpu --user-data-dir="$m6_results/chrome" \
  --no-pdf-header-footer --print-to-pdf="$PWD/reports/m6/deck.pdf" \
  "file://$m6_results/slides.html"
```

Replace `chrome` with the installed Chrome or Chromium executable. Verify the review evidence in [#22](https://github.com/AER00/SWSN-project/issues/22), [#33](https://github.com/AER00/SWSN-project/issues/33), [#23](https://github.com/AER00/SWSN-project/issues/23) and [#24](https://github.com/AER00/SWSN-project/issues/24). Record the rehearsal in [#25](https://github.com/AER00/SWSN-project/issues/25), receipt in [#26](https://github.com/AER00/SWSN-project/issues/26) and defence package in [#27](https://github.com/AER00/SWSN-project/issues/27).
