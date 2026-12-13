# M6 rerun provenance

The core grid was rerun from a fresh `git archive` of `b34c16b5783b9b521308cd6154fdb960a9fc3b3b`. The external revision pin identifies the source because the archive has no Git metadata and the generated per-seed manifests record a null commit. The input data were linked into this exported tree and verified offline before running the grid. The reference is the checked-in [M5 protocol v3 evidence](../m5/v3/PROVENANCE.md). The actual M5 submission receipt and revision remain pending.

| Input | Revision or SHA-256 |
| --- | --- |
| Protocol | `cd789768fde2d5df44ee23e623f5af288cfa44d32a702a74bfaef72efd6abfca` |
| Dataset registry | `d39af8dac461928951057b35af524405ae60ea0558cc26626e1d6f10a7a4d889` |
| Corruption ladder | `9429a9b0bfb71509be83d483ba7af2e9195f05a880123b0c6f38c066abf1f0d3` |
| uv lockfile | `a2895a1e4fa989f029ded25d5e1afa968498249b46b17efcb6a6d9f8d19db725` |
| Datasets | Olist v2 (9 files) and Instacart v1 (6 files). [Registry checksums](../../data/datasets.yaml) |
| E5 model | `614241f622f53c4eeff9890bdc4f31cfecc418b3`, weight file SHA-256 `1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477` |

The isolated environment used Python 3.13.16 on macOS 15.7.4 arm64, Valentine 1.1.0, pandas 3.1.0, RapidFuzz 3.14.6 and PyYAML 6.0.3. The embedding diagnostics used the archived source, the cached model snapshot, and the existing Python 3.13.16 environment with torch 2.15.0, transformers 5.24.0 and sentence-transformers 6.3.0. The order-preserved shuffle kept all 71 E5 ranks, with maximum cosine difference 2.98 × 10⁻⁷. The corresponding runs in the archived M5 bundle agree within 10⁻⁶. Exact equality and RapidFuzz agree exactly.

The archived checkout passed 198 tests and lint. The candidate with the diagnostic split fix passed 199 tests and lint. The candidate diagnostics used the locked environment and the updated L4 audit and DistributionBased source. [Runbook and comparison rules](../../docs/m6-status.md#reproduce-the-candidate)

The corrected [diagnostic CSVs](diagnostics/) retain seed-42 results. The DistributionBased table omits runtime and replaces the local CBC executable path in the three errors. The runbook regenerates detailed unmodified outputs.

## Result

[Reconciliation](comparison.json) passed all 39 checks. The grid contained 9,600 unique runs with zero failures and 49,201 ranked predictions. The COMA-equivalence check matched all 1,200 control keys and 3,619 ranked pairs per matcher with zero maximum score difference. Recovery@1 excluded zero runs. Recovery@3 flagged 2,400 runs as degenerate, 2,120 runs had an ambiguous positive and 440 had an ambiguous trap. Across all matchers, seeds, levels and modes, 1,107 of 2,400 annotated trap instances appeared in the returned candidates. The repeated S3 correspondence accounts for 800 opportunities across the full grid.

[Split input checks](split_inputs.csv) show nonempty, disjoint prior/train keys for every seed. [Dataset L2 breakdown](dataset_l2.csv) contains the seed-level observations behind the report's per-dataset table. Across both weighting rules, the mean COMA difference is positive on Instacart and negative on Olist at cumulative L2.

[Header sensitivity](header_sensitivity.csv) recomputes cumulative-L2 Recovery@1 comparisons on the same ten seeds, dropping entire pair-seed cases if a documented positive has an ambiguous source header. This exploratory subset contains 67 of 120 cases and 87 of 180 correspondences. The review command regenerates both the full-grid and subset estimates using the declared pair and correspondence weighting.
