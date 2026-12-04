# M5 protocol v1: three hashes and their diffs

The first ten-seed grid was run under three byte-different protocol files. Each file is
preserved here; the SHA-256 in each row is the value the run manifests recorded in
`inputs_sha256.protocol`.

| Snapshot | SHA-256 | Used by | Diff from the previous snapshot |
| --- | --- | --- | --- |
| `protocol_v1_pilot.yaml` | `ee1da598…4ce7ce919` | two-pair pilot | — |
| `protocol_v1_seeds42-45.yaml` | `bdcdd92e…b7ef` | seeds 42–45 grid | added `metric_definitions` and `ranked_output` paragraphs |
| `protocol_v1.yaml` | `6a5d5ddd…8cdf5` | seeds 46–51 grid, first summary | added the column-follow-up `categorical_max_distinct`, `levels`, `distractor` and `outputs` fields |

The three diffs are documentation only: no matcher, seed, metric or exclusion changed.
The design was constant; the file hash was not. That is exactly the defect v2 corrects —
the final grid runs under one protocol file and `summarize` refuses to proceed unless all
ten manifests agree with its hash.

The snapshots were recovered byte-for-byte by replaying the file's edit history from the
session transcript and checking each replay against the hash stored in the run manifests.

## What is archived

`evaluation/m5/v1/` holds the v1 grid and everything derived from it: the per-seed runs and
predictions, the summaries, the first L4 audit, the first DistributionBased reproduction,
the first translation and column-level outputs, and the pilot. Those files are preserved,
not deleted, and are not used by the v2 report.

`evaluation/m5/` at the top level belongs to v2: one protocol file, one protocol hash, one
set of runs, one set of summaries. The only v1-named files at the top level are the
snapshots above and this changelog.
