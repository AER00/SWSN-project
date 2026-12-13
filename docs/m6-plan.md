# Milestone 6 final report, repository and defence

**Milestone due 18 January 2027.** Target **11 January 2027** for early submission and **8 January** for rehearsal. Dates use Europe/Warsaw. Ashley confirms the course submission time, channel, required file formats and defence slot before the team commits to a presentation length. If the submission channel opens after 11 January, lock the reviewed package on that date and submit when it opens. The [M6 milestone](https://github.com/AER00/SWSN-project/milestone/4) lists the issues, and the [Kanban board](https://github.com/users/AER00/projects/2/views/1) tracks their owners, dates and status.

The [M6 evidence record](m6-status.md) tracks the rerun, corrections, review candidate and outstanding acceptance gates.

## 1. Start from the submitted M5 evidence

The incoming bundle is the exact M5 commit and protocol hash, tracked summary and diagnostic outputs, PDF and editable report, figures, deck and submission receipt. Ashley brings this from [M5 submission and handoff](https://github.com/AER00/SWSN-project/issues/38). Reconcile the bundle with the [M5 finish plan](M5-finish-plan.md) and the [M5 status and handoff](m5-status.md) before treating any planned task as completed.

On kickoff, record the submitted M5 grid coverage, test and lint results, confirmed findings, open errors, unavailable diagnostics and what was actually sent. If the M5 bundle is partial, give each outstanding item a named owner and make the relevant completion a dependency of the M6 clean rerun. Use the submitted result set as the comparison reference. Label any later correction with the old and new values, denominators, reason and protocol or code revision.

## 2. Split the work across all four people

| Person | Owns | Hands off | Signs off |
| --- | --- | --- | --- |
| **Ashley Jurga** (`rybijakKarpiowy`) | Scope and feedback #21, deck #24, rehearsal coordination #25 and submission #26. Confirm the course instructions and deadlines. Own the release candidate and receipt. | Prioritized feedback log, deck and speaker notes, rehearsal checklist, submission links and exact release revision. | Clean setup instructions, story and submission package. Paweł is backup submitter. |
| **Paweł Laszczyk** (`AER00`) | Final report #23. Review benchmark correctness in #22 and any method changes. Own the third-dataset option only if accepted in #21. | Editable report and PDF, approved wording for method and evaluation, run guidance and claim index. | Pair definitions, distortions, matcher comparisons, ablations and provenance. |
| **Jakub Laskowski** (`Laskya`) | Clean benchmark rerun #22 and independent number checks. Own the second translation option only if accepted in #21. | Reproduction log, key and metric diffs, denominator checks, translation evidence and issues for any discrepancy. | Raw and one-to-one outputs, candidate eligibility, retrieval controls and numerical claims. |
| **Jakub Górniak** (`JakubGorniak-git`) | Evidence and figure freeze #33 and defence backups #27. Own the semantic specificity option only if accepted in #21. | Final SVGs and captions, result-to-figure index, findings and limits review, offline kit and Q&A evidence. | Negative controls, DistributionBased coverage, limitations and PDF/deck figure consistency. |

Each handoff should include the issue, reviewed commit, command or calculation, expected and actual output, and open limitations. Put evidence links in the relevant card. Use Ready when prerequisites are met, In progress when the owner starts, In review when evidence is available, and Done after acceptance.

## 3. Work packages and acceptance gates

### 14–17 December · Scope, feedback and carryover · Ashley · [#21](https://github.com/AER00/SWSN-project/issues/21)

1. Read the actual M5 submission and course instructions. Track each piece of feedback or unfinished item with its source, affected claim or artifact, priority, owner, issue, and check that would resolve it. Start on known blockers while formal feedback is pending.
2. Agree on the final claims the report needs to establish. Preserve the distinctions between raw and one-to-one matching, pair and correspondence weighting, fixed datasets and exploratory transfer, label retrieval and column-level matching.
3. Freeze the required experiment list, the evidence needed for every conclusion, and the review schedule. For a method change, record the correction, why it is needed, the inputs it affects and which artifacts must be regenerated.
4. Decide whether any optional experiment below is small enough to finish and review before 21 December. If the core rerun or remaining M5 corrections threaten the evidence freeze, put optional work after the submission.

**Exit gate.** The team can identify the M5 baseline, every outstanding blocker has an owner, optional work has a recorded scope decision, and Laskowski has a specific clean-rerun target.

### By 19 December · Independent clean rerun · Laskowski · [#22](https://github.com/AER00/SWSN-project/issues/22)

1. Use a clean checkout of the agreed commit and the repository lock. Record platform, dependency lock, data/model revisions and hashes, commands and run output directory. Verify checksums for both admitted datasets and verify the pinned model revision if running embeddings.
2. Run the tests and lint, a smoke benchmark and a pilot summary. Run the full declared grid and diagnostics only after the smoke output and its summary are usable.
3. For an unchanged M5 core grid, reconcile all 9,600 keys over seeds 42–51, 12 pairs, five levels, eight matchers and two modes. Check raw results, prediction files and version metadata per seed. Report successful, failed and ineligible rows, nonempty/disjoint split inputs, traps, degeneracy and ambiguity.
4. Compare to the submitted M5 bundle. Check cumulative L2 Recovery@1 under both weighting rules, both dataset slices, the paired differences, the ablation effect, the S3/S4 counts and secondary metrics. Compare L4, DistributionBased and the translation cases to their expected outputs. Report any allowed tolerance and whether it applies to scores or elapsed time.
5. For a mismatch, save a minimal repro with exact inputs and identify the first divergent stage. Paweł reviews method changes, Górniak reviews diagnostics, and Ashley checks whether the documented clean-checkout setup needs an update.
6. The all-cleanup-off control was resolved in M5 protocol v3: `normalised_coma_no_cleanup` is now a COMA-parity control that reproduces Valentine COMA exactly (1,200/1,200 runs, `evaluation/m5/v3/coma_parity_check.csv`), and the earlier Jaccard/median variant is kept as `normalised_coma_jaccard_no_cleanup` for reference only. Rerun `python -m swsn.m5 parity` in the clean rerun and expect zero mismatches. Neither control isolates cleanup relative to COMA; decide in #21 whether M6 needs a COMA-scored cleanup ablation (`CanonicalComa` with switches on) before claiming that.

Run the entry points from the reviewed checkout. Use a separate output directory for comparisons with the M5 archive, and use the exact diagnostic commands from the accepted M5 runbook.

```bash
uv run --locked python -m swsn.download --offline --only olist instacart
uv run --locked pytest
make lint
m6_rerun_dir=$(mktemp -d)
uv run --locked python -m swsn.m5 --out "$m6_rerun_dir" grid --seeds 42
uv run --locked python -m swsn.m5 --out "$m6_rerun_dir" summarize --allow-incomplete
uv run --locked python -m swsn.m5 --out "$m6_rerun_dir" grid
uv run --locked python -m swsn.m5 --out "$m6_rerun_dir" verify
uv run --locked python -m swsn.m5 --out "$m6_rerun_dir" parity
uv run --locked python -m swsn.m5 --out "$m6_rerun_dir" summarize
```

**Exit gate.** A reviewer can reproduce the baseline or explain each intentional change. A missing key, incompatible provenance or unresolved headline discrepancy stays open and blocks the evidence freeze for that claim.

### By 21 December · Evidence freeze and figures · Górniak · [#33](https://github.com/AER00/SWSN-project/issues/33)

1. Pin the accepted code revision and exact result set after #22 has passed. Preserve machine-readable counts and denominators, summaries, run metadata and diagnostic source paths. Keep optional runs identified by their own protocol, input checksums and scope.
2. Build an index for each main figure, table and headline. Include the source file and slice, statistic and units, the seed/pair or correspondence denominator, matcher, mode and level, and the figure or table location. Capture any dataset-specific result that otherwise requires digging through local run logs.
3. Regenerate the recovery, ablation and pipeline figures and any accepted diagnostic visuals. Inspect axis units, legibility, color/marker encoding, legend consistency, caption claims, and how the figures appear in the report and deck.
4. Publish working figures and a PDF proof to Paweł and Ashley. If a valid correction lands after freeze, update the result index, corresponding prose and slides together and record who rechecked the change.

**Exit gate.** Every proposed report or slide result has an approved source and a reproducible extraction. Górniak hands over the locked bundle, figure sources and PDF proof.

### By 28 December · Final report · Paweł · [#23](https://github.com/AER00/SWSN-project/issues/23)

- Write the final narrative around the problem, method, evaluation design, findings and limitations. Describe how data and correspondences were selected, how corruption and matching work, and why alternative averaging choices can change the interpretation.
- Report v3 results with their actual eligibility and counts. Keep fixed benchmark evidence, per-dataset variability, ablations, negative controls and any optional exploration distinguishable. Use language consistent with the admitted datasets and measured effect.
- Recheck each citation against the source information already collected or the published paper. Verify figures and captions, DOI or publisher links, method names and all cross-references. Include data provenance, versioned protocol and clean reproduction instructions.
- Have Laskowski audit metrics, Górniak audit figures and limitations, and Ashley review scope, readability and course requirements. Regenerate the final PDF from the reviewed editable source. Check page breaks, links, fonts and superseded dates. Record any feedback postponed and why.

**Exit gate.** The PDF, editable source, bibliography, figure index and reproducibility instructions agree at the same reviewed revision.

### 4–11 January · Deck, rehearsal and submission · Ashley

| Date | Card | Do | Pass condition |
| --- | --- | --- | --- |
| **4 Jan** | [#24 deck and notes](https://github.com/AER00/SWSN-project/issues/24) | Build from the final report and indexed figures. Outline motivation, pipeline, evidence, limitations and takeaways in the confirmed time slot. Write notes and appendix slides for sampling, ablations, translation, limitations and reproduction. Export offline copies. | A four-person read-through agrees on the story, every slide number traces to evidence, and notes cover presenter transitions. |
| **8 Jan** | [#25 rehearsal](https://github.com/AER00/SWSN-project/issues/25) | Rehearse end to end using the intended files and hardware with a timer. Test the PDF/PPTX offline and open the repository from a clean checkout. Each presenter answers one evidence question and practices the handoff. Record fixes, an owner and retest for each blocker. | The talk fits the confirmed slot, transitions and backup work, and blocking rehearsal findings are closed or assigned a resolution before release lock. |
| **11 Jan** | [#26 final submission](https://github.com/AER00/SWSN-project/issues/26) | Freeze one candidate revision. Verify report, source, deck, notes, results, figures, reproducibility links and course access. Ashley submits and Paweł backs up. Record exact submitted revision, links and receipt. | A second person verifies that a reader with the intended access can open the submitted artifacts. If the portal is unavailable, the reviewed bundle is ready and the confirmed opening time has an owner. |
| **18 Jan** | [#27 defence kit](https://github.com/AER00/SWSN-project/issues/27) | Górniak curates the kit and all four review it. Keep offline report, deck, notes, compact tables and provenance. Verify the receipt and exact defence schedule. | All four have an accessible copy. Answers link to evidence. The final package and receipt are on the board. |

**Defence allocation.** Ashley covers the project question, scope and reproducibility. Paweł covers sampling, the corruption ladder, matcher design and ablations. Laskowski covers paired statistics, strata, eligibility and translation. Górniak covers L4, DistributionBased, limits and failure cases. Prepare backup answers about the sample and denominator choices, why M4 and corrected M5 differ, how absent categories or degenerate rankings are handled, whether the translation score survives distractors, and what a new dataset would and would not establish.

## 4. Optional work for the 17 December scope decision

M5 already demonstrated that multilingual embeddings find Portuguese–English label
translations: E5 achieved 60/71 top-1 retrieval. M5 also tested the embedding as an
instance signal in a column-level matcher and found that it did not improve rank, while
a payment-type distractor remained semantically similar to the true category. The optional
M6 work should preserve this distinction: label retrieval is an independent diagnostic,
while any core-matcher integration is a separate experiment requiring predeclared
specificity and a reviewed benchmark improvement.

| Candidate | Owner and reviewer | Acceptance before inclusion |
| --- | --- | --- |
| [#39 Third documented dataset](https://github.com/AER00/SWSN-project/issues/39) | Paweł, reviewed by Górniak | Licensed, versioned inputs and independently documented positives and negatives. Frozen sampling and strata, reproducible run, and separate per-dataset results. |
| [#40 Second translation case](https://github.com/AER00/SWSN-project/issues/40) | Laskowski, reviewed by Ashley | Independent mapping, frozen lexical and embedding runs, mapping-preserved shuffle, exact rank denominators and a documented limitation. This remains a label-retrieval study unless M6 also approves a separate integration experiment. |
| [#41 Semantic column specificity](https://github.com/AER00/SWSN-project/issues/41) | Górniak, reviewed by Laskowski | Determine whether a predeclared specificity adjustment can distinguish true translated targets from distractors and preserve ranks. Evidence must include false positives and true-target ranks. Do not merge it into the core matcher unless a separately reviewed benchmark shows a material improvement. |
| [#42 Reproducibility hardening](https://github.com/AER00/SWSN-project/issues/42) | Ashley, reviewed by Paweł | Focused regressions for measured M5 failures and a repeatable, documented clean run. Keep solver experiments traceable and separate from the benchmark comparison. |

The #21 decision should record the reason, reviewer, evidence deadline and affected report claims. If a result is incomplete or inconclusive at freeze, move the remaining work to future directions and include only results the reviewer can substantiate.

## 5. Final release checklist

- [ ] Feedback and M5 carryover have an evidenced outcome or a named limitation.
- [ ] Clean tests, lint, grid verification, summaries and diagnostics are linked with exact versions and paths.
- [ ] Every headline, number and axis in the final report and deck maps to the accepted data and denominator.
- [ ] Editable source, PDF, figures, slides, notes and README are accessible at the same reviewed revision.
- [ ] Timed rehearsal, clean-checkout smoke and offline fallback have passed. Each presenter has Q&A evidence and a backup.
- [ ] Ashley records the actual submission receipt and revision. Completed GitHub cards link to their accepted outputs.
