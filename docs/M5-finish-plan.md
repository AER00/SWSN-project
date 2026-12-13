# M5 finish plan

This plan tracks the remaining work needed to make the M5 evidence internally
consistent and ready for final review and submission. The current report and
presentation are drafts; do not treat an unverified result or a pending human
sign-off as complete.

## Status, 13 December 2026 (evening)

| Step | State | Evidence |
| --- | --- | --- |
| 1. Parity contract | Done | `changes_from_v2.parity_contract` in [protocol v3](../evaluation/m5/protocol.yaml); [m5.md](m5.md#correction-protocol-v3) |
| 2. No-cleanup variant follows COMA | Done | `CanonicalComa` in [coma_parity.py](../src/swsn/extension/coma_parity.py); full NormalisedComa and the four ablations unchanged; v2 variant kept as `normalised_coma_jaccard_no_cleanup` |
| 3. Regression tests | Done | [test_coma_parity.py](../tests/test_coma_parity.py): exact-name, renamed, tied, empty/missing, three-table, orientation, 20 random cases, `run_pair` L0–L4 |
| 4. Reviewer verifies parity | **Open — needs a person.** The grid was run before human review to meet the deadline; the reviewer can check the contract, the tests and [coma_parity_check.csv](../evaluation/m5/v3/coma_parity_check.csv) (1,200/1,200 identical). Outputs are in a new directory and nothing earlier was overwritten | [v3 provenance](../evaluation/m5/v3/PROVENANCE.md) |
| 5. Recompute and update artifacts | Done | v3 summaries, paired differences, figures, HTML/PDF report, deck, README, `docs/m5.md`, `docs/extension.md`; prior v2 control values reported beside the corrected ones |
| Finish gate: grid, verify, summaries, diagnostics, tests, lint | Done | 9,600/9,600 keys, 0 failures; diagnostics in `evaluation/m5/v3/diagnostics/`; all tests and lint pass |
| Finish gate: independent review of parity, denominators, headlines, limitations, report/PDF/figures/deck consistency | **Open** — #20 | [headline_evidence.csv](../evaluation/m5/v3/headline_evidence.csv) indexes every number for the reviewers |
| Finish gate: four-person sign-off | **Open** — [#20](https://github.com/AER00/SWSN-project/issues/20) | — |
| Finish gate: submission receipt and submitted revision | **Open** — [#38](https://github.com/AER00/SWSN-project/issues/38) | — |

Two further defects were found and fixed while finishing: the report, deck and `m5.md`
tables still carried v1 grid values (the prose had partly moved to v2), and the translation
order-invariance control declared in protocol v2 was not implemented. Hashed YAML inputs are
now pinned to LF in `.gitattributes`, because the v2 manifests' protocol hash was the CRLF
form of the file and would not verify on another platform.

## Required matcher-equivalence review

**Requirement:** `NormalisedComa` with all cleanup switches disabled should be
equivalent to Valentine COMA with instances enabled, as configured by the M5
protocol.

Equivalence must be checked at the matcher-output level, not inferred from
similar aggregate recovery scores. The current implementations use different
instance signals and candidate-selection rules: NormalisedComa uses Jaccard
overlap and a median-positive filter, while Valentine COMA uses TF-IDF instance
similarity and bidirectional best-match selection. Therefore, the current
all-cleanup-off result is not yet a COMA-equivalence control and must not be
presented as isolating cleanup alone.

1. Define the parity contract for scores and returned column pairs, including
   expected floating-point tolerance and behavior for ties, empty values, and
   missing values.
2. Update the no-cleanup variant so it follows the Valentine COMA scoring and
   candidate-selection behavior while leaving the four cleanup rules disabled.
   Keep the full NormalisedComa method and its existing cleanup ablations
   separately identified.
3. Add focused regression tests that compare the no-cleanup variant with
   Valentine COMA on exact-name, renamed-column, tied-candidate, and empty or
   missing-value cases.
4. Have a reviewer verify parity before running the corrected M5 benchmark.
   Preserve the existing release-candidate evidence; write corrected outputs
   to a new versioned directory with code, protocol, data, and dependency
   provenance.
5. Recompute affected summaries and paired comparisons from the corrected
   outputs. Update the report, editable source, figures, deck, and README
   together; clearly distinguish prior results from corrected results.

## Remaining finish gates

- Run the corrected grid, strict verification, summaries, diagnostics, tests,
  and lint. Record successful, failed, and ineligible rows and retain the
  per-seed manifests and prediction evidence.
- Independently review matcher parity, denominators, headline values,
  limitations, and consistency across the report, PDF, figures, and deck.
- Complete the four-person review/sign-off tracked by GitHub issue #20. Keep it
  open until the review is actually recorded.
- Submit the reviewed package and record the actual submission receipt and
  submitted revision tracked by GitHub issue #38. Keep it open until the
  receipt exists.
- Link accepted evidence from the relevant M5 issues and close only the cards
  whose acceptance evidence and required review are complete.

## References

- [M5 protocol](../evaluation/m5/protocol.yaml)
- [M5 results and interpretation](m5.md)
- [M5 status and handoff](m5-status.md)
- [M6 plan](m6-plan.md)
