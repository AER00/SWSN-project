# M5 completion plan and M6 handoff

**Status checked 13 December 2026.** The GitHub milestones are dated **14 December 2026** for M5 and **18 January 2027** for M6. All times below are Europe/Warsaw. The course submission time and channel are still to be confirmed. Ashley owns that check at kickoff. Plan to submit **by 23:00 on 13 December** so the team has time to verify the upload before the GitHub due date. Use 14 December for further submission work only if the course deadline permits it.

This is the execution plan. The [original M5 plan](milestone5-plan.md) records the research questions and report requirements. The [corrected M5 protocol](../evaluation/m5/protocol.yaml) governs all final measurements. The [Kanban board](https://github.com/users/AER00/projects/2/views/1) records task ownership and status. Assignments below preserve the existing card owners and propose reviewers and backup owners for this finish.

## 1. Starting point and submission scope

| Area | Verified state on 13 December | Work needed |
| --- | --- | --- |
| Corrected grid | No v2 run directory or final summary CSVs in the checkout. The previous three-pair v2 pilot completed 240 matcher runs, then crashed during summarization because `n_gt_ambiguous` was treated as a stratum. The split pair sampled 50,920 source rows and 53,018 target rows in that pilot. | Fix the summary path, pass the pilot, run all ten seeds and both modes, verify and summarize. |
| Archived grid | The ignored `evaluation/m5/v1/` contains 9,600 records and 51,658 ranked predictions. All 800 `instacart_prior__train` runs had an empty target and Recovery@1 ranged from 0.00 to 1.00. The [protocol snapshots and changelog](../evaluation/m5/protocol_v1_changelog.md) preserve the earlier hashes. | Preserve the archive. Use corrected data for all M5 headline values. |
| Quality gates | pytest reports 160 passed and one failed on the stale protocol status assertion. Ruff reports `S110` in the benchmark and `RUF046` in the L4 audit. | Fix the failures and add a focused regression for the summary crash. |
| Diagnostics | L4 has threshold-crossing code but still samples the split pair with the old rule. DistributionBased still lacks the historical variable-parsing check and corrected split sampling. Translation still shuffles against a changed answer key. The semantic follow-up always adds the distractor and still labels renamed ground truth incorrectly. | Finish each diagnostic implementation before running it and review each output against the v2 protocol. |
| M4 reproduction | The original comparison CSV is in the ignored archive. The current runner applies corrected split sampling even with the M4 YAML, so a current-runner rerun differs from the checked-in M4 scores. | Reproduce using the historical runner and label the result as a historical reproduction. |
| Submission artifacts | The committed HTML, PDF, eight-slide deck and two SVGs use v1 results. The M4 reproduction link is broken. The report still needs a pipeline diagram. The deck builder refreshes charts and uses hard-coded slide copy and tables. All nine M5 board cards are in Backlog. | Update every number, caption and conclusion from v2. Rebuild and review the deliverables, then update the board with evidence links. |

**M5 submission package.** A verified second round of results, the seven-section technical report draft in editable HTML and PDF, the presentation, recovery and ablation figures plus a pipeline diagram, a reproducible repository entry point, and a Kanban board with links to the outputs. Ship the report as the **M5 submission draft** for M6 review. Remove the obsolete 23 November draft date and any placeholder wording or stale claims.

## 2. Ownership and handoffs

| Person | Accountable work | Review assignment | Backup |
| --- | --- | --- | --- |
| **Ashley Jurga** (`rybijakKarpiowy`) | Release lead. Confirm the deadline, own the final integration branch and evidence index, coordinate M4 reproduction and manifests, assemble the PDF and deck, publish the links and submit. Owns #14, #19 and coordinates #20. | Verify that the README, figures, report and deck point to the exact release commit and result bundle. | Paweł can take over packaging and submission coordination using Ashley's handoff. |
| **Paweł Laszczyk** (`AER00`) | Benchmark lead. Fix grid and summary blockers with Laskowski, operate the v2 run, verify the keys and sampling, produce the paired comparisons and ablations, and update the method and evaluation text. Owns #16 and #18. | Review the L4 audit against the exact sampled inputs and verify that the split control stays disjoint. | Ashley can resume the grid from the run directory and seed log. |
| **Jakub Laskowski** (`Laskya`) | Metrics and translation lead. Own the stratum regression, S3 and degeneracy review, label retrieval and the two column cases. Review pair versus correspondence weighting. Owns #15 and #17. | Independently recompute the primary comparison, verify reported denominators and spot-check result links in a clean checkout. | Jakub Górniak can take over the column diagnostic once the label baseline is validated. |
| **Jakub Górniak** (`JakubGorniak-git`) | Diagnostics and findings lead. Own the L4 audit, DistributionBased cases and environment records, limitations, and an independent figure check. Owns #31 and #32. | Review translation controls and independently verify the report's negative-control claims. | Paweł can take over L4 and document any DistributionBased case still pending. |

Each handoff should include the **commit or patch link, exact command, protocol hash where applicable, output path, passing checks, and any open limitation**. Keep the four work areas in separate commits or branches. Paweł owns integration of benchmark and diagnostic code before the core run, and Ashley owns integration of the final result bundle and report artifacts. Avoid simultaneous edits to the same report file. Each section owner can hand Ashley a reviewed patch or exact replacement text.

## 3. M5 work packages

### A. Pass the pilot and freeze the run inputs

**Owner Paweł. Reviewers Laskowski for metrics and Ashley for provenance.**

1. Fix `stratum_summary` to enumerate declared positive strata or require a matching recovery column. Keep ambiguity and collapse counts available as separate diagnostics. Add a regression with a positive stratum and nonzero ambiguity so the original crash would fail the test.
2. Update the stale protocol test to assert the intended v2 version and status. Log failed warm-ups with pair and matcher context and keep elapsed warm-up time outside timed runs. Remove the redundant int cast. Allowlist `denominators.csv` narrowly.
3. Check that the v2 runner and its diagnostics honor the declared `max_distinct_join_keys` setting and reuse the split-sampling rule. Preserve the historical M4 sampling path when reproducing M4. Keep two fixed-slice pairs identified, and give both modes the same input sample for each seed and pair.
4. Check the three pilot pairs below. Require 120 unique run keys per mode, the active protocol hash, readable ranked predictions, nonempty split inputs, and a successful partial summary. Spot-check a renamed trap against a known original annotation. Check at least one ambiguous source and confirm its effect on reported counts. Check that only the relevant Recovery@k is flagged when the candidate count is small. Save the pilot output outside the full-grid directory.

Run from the repository root with the locked environment and local data.

```bash
uv run --locked python -m swsn.download --offline --only olist instacart
uv run --locked pytest
make lint
m5_pilot_dir=$(mktemp -d)
uv run --locked python -m swsn.run_benchmark --extension \
  --protocol evaluation/m5/protocol.yaml \
  --pairs instacart_prior__train instacart_products__aisles olist_products__translation \
  --seed 42 --predictions --out "$m5_pilot_dir/runs/seed=42"
uv run --locked python -m swsn.m5 --out "$m5_pilot_dir" summarize --allow-incomplete
```

**Handoff to B.** Record the code commit, protocol SHA-256, registry and ladder hashes, dependency lock, data checksum result, pilot row counts and summary paths. Freeze measurement settings at that point. A change to scoring, sampling or the protocol during the run needs a recorded reason and a fresh compatible result set.

### B. Run the core grid and publish its evidence

**Owner Paweł. Ashley operates backups. Laskowski signs off on denominators.**

1. Use the existing final destination `evaluation/m5/`. Confirm any seed being resumed belongs to the frozen inputs and has both result files, both ranked prediction files and its manifest. Compare per-seed result counts with 480 rows per mode. Resume clean seeds and rerun a stale or incomplete seed explicitly with `grid --seeds <seed> --force` after preserving any evidence needed to diagnose it.
2. Run seeds **42–51**, 12 pairs, five levels, eight matchers and two modes. Use one process as the writer of the final run directory. Log wall time and completed seeds. Start with seed 42 to confirm the full 12-pair path, then run the remaining seeds in the same directory while the diagnostics and report shell progress in parallel.
3. Run strict verification and summarize. Expect **9,600 unique keys**, zero missing or extra keys and one matching protocol hash. Separately check successful versus failed run counts, ranked prediction coverage for each seed and mode, and sample counts. A result key can exist for a failed run, and a key check alone cannot certify the prediction files or the scoring outcome. Record the impact of failures or ambiguity on eligibility.
4. Audit the primary comparison at **cumulative L2 Recovery@1** for NormalisedComa versus COMA and Jaccard. Compute paired per-seed differences on common successful and eligible pairs, means, observed ranges and positive/zero/negative counts. Check pair-weighted and correspondence-weighted values and denominators side by side, both dataset slices, the sensitivity without `products/aisles`, and the numeric/unit and other ablations. Treat seed ranges as descriptive variation on the fixed benchmark.
5. Produce S1–S3 hits and denominators, S4 trap hits and opportunities, and the S3 Recovery@2 and degeneracy check for #15. Verify raw and greedy one-to-one outputs, precision at top 10%, MRR, recall at ground-truth size and any stated timing comparison. For each statistic include the mode, level, matcher, contributing seed/pair counts and relevant correspondence count. Mark an empty stratum as unavailable.

```bash
uv run --locked python -m swsn.m5 grid --seeds 42
uv run --locked python -m swsn.m5 grid
uv run --locked python -m swsn.m5 verify
uv run --locked python -m swsn.m5 summarize
```

**Handoff to E.** Provide `grid_check.csv`, `summary_by_matcher.csv`, `paired_differences.csv`, `strata.csv`, `secondary_metrics.csv`, `one_to_one_metrics.csv`, `sampling_summary.csv` and `denominators.csv`. If an S4, S3 or dataset-slice headline is missing from those outputs, add a compact evidence table or a reproducible extraction for it. Keep the per-seed manifests and ranked outputs available to reviewers. Include a small tracked provenance record so a clean clone can identify the release results without the local run directory.

### C. Run the diagnostics and decide what the evidence supports

**Owners Laskowski for translation and Górniak for L4 and DistributionBased. Paweł reviews sampling consistency.**

| Diagnostic | Implementation and run | Evidence required at handoff |
| --- | --- | --- |
| L4 audit | Reuse the final split and join-aware sampling rules. Measure the incremental change from cumulative L3 to L4 and attribute changes to the individual operators. Track ambiguous source columns explicitly. | Changed cells or distinct values per operator and column. Report how many correspondences were already below threshold, newly crossed it, remained above it or could not be measured. Keep opaque recoding separate from synonym/translation coverage. Hand off the changes CSV, correspondence CSV and summary. |
| DistributionBased | Use the pinned environment and corrected sampling for the L0 coverage run. Recover the historical solver and variable-parsing cases from the findings and archived evidence. Attempt both with traceable inputs. Time-box deeper diagnosis once a case outcome is recorded. | Give the exact reproduction command and identifiable inputs, seed, versions, solver platform, per-case error or success, and attempted/successful/failed denominators. If the solver failure prevents reaching variable parsing, record that explicitly. Keep this experiment outside the eight-matcher grid. |
| Label retrieval | Run 71 Olist mappings against exact equality, RapidFuzz and the pinned E5 revision. Preserve true targets by label identity when independently permuting both input vocabularies. Keep the mapping-destroyed negative control separately labeled. | Aligned and mapping-preserved results should agree on ranks and retrieval metrics, with any floating-point tolerance documented. Report top-1 count, Recall@3, MRR, ties, misses and representative successes and failures. Record the model revision and package versions. |
| Column follow-up | Proceed after confirming the protocol's label-retrieval gate. Run two-target and distractor cases at L0 and cumulative L2 with both matchers. Remap the source ground-truth label and flag ambiguous renames. | For each case, level and matcher, record both mapped targets, ground-truth flags, rank, filter status, Recovery@2, and the distractor rank and scores when present. Distinguish label retrieval performance from column-level specificity. If the follow-up remains inconclusive, report the measured ranks and the limitation. |

Run `make m5-diagnostics` after it invokes the required controls. Individual diagnostic commands can run independently while the grid progresses. Confirm the pinned model is available early so embedding setup does not stop the core work. Give Ashley measured outcomes and source paths before the final prose update. Where a diagnostic fails or is incomplete, give the attempted scope and exact failure so the report can state the limitation accurately.

### D. Reproduce the historical M4 baseline independently

**Owner Ashley. Reviewer Laskowski. Run in parallel with A–C.**

1. Export a separate historical source checkout from the commit used for the M4 artifacts. Start by checking `109d5e0` and confirm runner, input and package versions against the archived M4 reproduction manifest. Use an isolated output directory and locally checksum-verified data.
2. Run the historical extension comparison with seed 42, the original protocol, both datasets and both modes. Keep the checked-in reference CSVs untouched. Run the current `swsn.m5 reproduce --reference evaluation/m4 --new <historical-output-dir>` from the M5 checkout to compare identities and shared scoring columns.
3. Expect 420 successful rows per mode, exact identities and matching scores within the comparison tolerance. Record the number of columns compared, commit, invocation and any mismatch. Save the comparison as `evaluation/m5/m4_reproduction_check.csv` and keep its manifest or provenance record. If the historical run cannot be reproduced before handoff, label the archived check as prior evidence and state the current attempt's result.

### E. Assemble and submit one consistent package

**Owner Ashley. Paweł owns methods, Laskowski tables and translations, Górniak findings and limitations.**

1. Set up the final document structure while A–D run. Keep the seven sections from the original plan. Add the pipeline diagram from pinned inputs and sampling through corruption, matching, scoring and outputs. Resolve the Starmie title and DOI against its [published paper](https://www.vldb.org/pvldb/vol16/p1726-fan.pdf) and check other reference links used in the report.
2. After receiving the evidence, update the HTML, `docs/m5.md`, the M5 note in `docs/extension.md`, and the deck's text and tables. Tie every number to a CSV and row selector or a documented calculation. Make the grid equation `10 × 12 × 5 × 8 × 2 = 9,600`. Label M4 and M5 results distinctly. State what holds for these datasets and what remains uncertain.
3. Regenerate the recovery and ablation SVGs with `uv run --locked python -m swsn.m5_report`. Update the [M5 presentation](../reports/M5%20%C2%B7%20Valentine%20on%20messy%20Kaggle%20tables.pptx) from the reviewed results. The `swsn.m5_deck` command rebuilds the generated reference deck at `reports/Valentine_M5_deck.pptx`. Render the final PDF from the updated HTML and record the renderer and command. Check figure clipping, captions, readable labels, denominators, fonts, stale dates and links in the PDF and presentation.
4. Commit the reviewed code, protocol, provenance, summary and diagnostic evidence, PDF, HTML, deck, figures and reproducibility instructions. Keep raw inputs and bulky per-run output under the existing local-data policy. In a clean checkout of the candidate commit, verify links, run the unit and lint gates, and rerun a representative smoke case using the README setup. Ashley and Laskowski independently check the headline values against the same candidate commit.
5. Update the [M5 issues](https://github.com/AER00/SWSN-project/milestone/3) with the actual outputs. Mark each card Done only after its owner and reviewer can point to the acceptance evidence. Use #19 for the assembled package, #20 for the four-person review and #32 for reviewed findings and limitations. Ashley verifies the submission channel, submits the release links, and records the receipt, submitted commit and artifact locations in the team handoff.

## 4. M5 schedule and cutoff decisions

| Internal target, 13 December | What must happen | Lead and fallback |
| --- | --- | --- |
| **15:30** | Kickoff. Verify course cutoff and access. Confirm the workstation, raw data, embedding cache, four owners and backups. Update the board to reflect work actually started. | Ashley. Paweł takes release coordination if needed. |
| **16:30** | Merge the minimum code for the core grid, pass tests and lint, and start the three-pair pilot. Draft the report structure and pipeline diagram in parallel. | Paweł and Laskowski on the pilot. Ashley on release shell. Górniak on diagnostics. |
| **17:15** | Pilot summary passes. Record frozen inputs and launch the final grid. Check the first complete seed and share its measured elapsed time and completion estimate. | Paweł. Ashley backs up the runner. |
| **19:30** | Check strict grid verification, summaries, M4 reproduction and diagnostic progress. Handoff available evidence and decide which pending work can still reach review. | All four. Ashley owns the scope decision and records it. |
| **21:00** | Lock the evidence included in the submission. Review all headline claims and finish the artifact builds, links and board evidence. | Ashley packages, Laskowski reconciles numbers, Górniak checks figures and limitations, Paweł checks methods and run provenance. |
| **22:15** | Clean-checkout smoke, PDF/PPTX review and four-person sign-off. Confirm the submitted artifact paths are accessible. | Ashley and all reviewers. |
| **23:00** | Submit, record the receipt and pin the release commit for M6. | Ashley, with Paweł as backup. |

**If time slips.** Prioritize the v2 core run, strict verification, reviewable report and deck, and the reproducibility links. Use the measured first-seed elapsed time to decide whether to aim first for seeds 42–46 in both modes, as allowed in the original plan. If all ten do not finish, keep strict verification marked incomplete, publish exact coverage and failure reasons, label any partial aggregate visibly, and avoid mixing v1 values into the v2 evidence. The full-grid definition of done stays open. If the column diagnostic is delayed, ship the verified label-level results and document the follow-up as pending. If the historical solver fault does not recur, report the observed outcome and limitations. Keep one accountable release owner and avoid last-minute method tuning.

**Definition of done for full M5.** Green tests and lint, successful pilot summary, strict v2 verification on 9,600 keys, checked prediction coverage, traceable headline counts, diagnostic outcomes with explicit limitations, and a historical reproduction check. The seven-section draft report, editable source, PDF, deck, figures and README all point to the same reviewed evidence. The clean-checkout smoke and submission receipt are recorded. Each completed board card links to its output.

## 5. M6 work plan

The [M6 milestone](https://github.com/AER00/SWSN-project/milestone/4) is due **18 January 2027**. The board targets **4, 8, 11 and 18 January 2027** for #24, #25, #26 and #27 respectively. Ashley confirms the course's exact submission and defence schedule. The [M6 completion plan](m6-plan.md) details the handoffs, acceptance checks and release work for all four people.

### Required work

| Target | Card and owner | Work and acceptance evidence | Reviewer or dependency |
| --- | --- | --- | --- |
| **14–17 Dec** | **#21 Ashley** | Pin the submitted M5 commit and results. Log feedback and every M5 carryover with source, severity, owner, reproduction and acceptance criteria. Confirm final report and defence requirements. Agree which M5 conclusions need correction and publish the M6 scope freeze. | All four review their tasks. Log unavailable feedback as pending and start on known carryover. |
| **19 Dec** | **#22 Laskowski** | Rerun tests, lint, data checks, full benchmark and diagnostics in a clean environment. Compare keys, protocol hash, output schema, primary scores, denominators, ties, failures and sample sizes with the M5 bundle. File discrepancies with runnable repros. | Paweł checks matcher and protocol behavior. Ashley checks the setup instructions. |
| **21 Dec** | **#33 Górniak** | Freeze the accepted result set and regenerate final figures, captions and tables into release paths. Maintain a source-to-figure index and record any deliberate deltas from M5. Render a working PDF. The final PDF is rendered again after the report text freezes. | Depends on #22 and closure of any measurement blocker. Laskowski checks values and denominators. |
| **28 Dec** | **#23 Paweł** | Finish final report text, tables and bibliography. Integrate M5 feedback and any new evidence approved at scope freeze. Cover motivation, method, evaluation, outcomes, validity limits and reproducibility. Release a reviewed PDF plus editable source. | Górniak reviews claims and limitations, Laskowski audits metrics, and Ashley reviews narrative and submission format. |
| **4 Jan** | **#24 Ashley** | Produce the final deck and speaker notes. Reuse final figures, label the units and denominators, and prepare appendix slides for sampling, ablations, translation, limitations and reproducibility. Place notes and the offline presentation copy with the release candidate. | Paweł checks the method, Laskowski the metrics and translation, and Górniak the negative controls. |
| **8 Jan** | **#25 all four, Ashley coordinates** | Run a timed rehearsal using the required slot once confirmed. Do a clean-checkout smoke and dry-run the offline fallback. Give each presenter one evidence handoff and a Q&A topic. Record issues, owners and retest dates. | Close blocking issues and rehearse the revised transitions. |
| **11 Jan** | **#26 Ashley** | Perform the early submission or upload the final candidate if the course channel is open. Verify commit, PDF, deck, required links and receipt. Preserve a checksum or exact revision for the submitted artifacts. | Paweł serves as backup submitter. All four sign off on the final candidate. |
| **18 Jan** | **#27 all four, Górniak curates backups** | Maintain an offline PDF/deck, summary tables and exact provenance. Prepare answers tied to evidence. Confirm submission receipt and defence readiness by the official cutoff. | Ashley covers scope and provenance, Paweł methods and ablations, Laskowski metrics and translation, Górniak diagnostics and limitations. |

### Optional scientific follow-ups

Decide on 17 December which follow-up fits ahead of the result freeze. Give accepted work a protocol, owner and deadline before inspecting the new results. Preserve the M5 protocol and report exploratory results with their own denominators. If an experiment lacks valid inputs or independent review by results freeze, document it as future work and continue the final report.

| Candidate | Owner and reviewer | Design and decision gate |
| --- | --- | --- |
| Third documented dataset | Paweł, reviewed by Górniak | Choose a licensed, versioned dataset with independently documented correspondences and negative cases. Record provenance, checksum, licence and the existing intake criteria. Define comparable sampling and pair strata before scoring. Report per-dataset metrics and the additional coverage separately from the fixed M5 pairs. |
| Second translation case | Laskowski, reviewed by Ashley | Use an independent documented mapping with sufficient distinct labels. Freeze lexical baselines, model revision, data splits where relevant, tie rules, rank metrics and a true-mapping-preserved order check. Keep it as a label-retrieval diagnostic unless M6 explicitly approves a separate integration test. |
| Column-level specificity | Górniak, reviewed by Laskowski | Predefine true targets and unrelated categorical distractors, score rules and evaluation cases. Test a single prespecified specificity adjustment against M5's existing semantic signal. Report false positives and true-target ranks and do not integrate into the core matcher unless independently reviewed benchmark evidence shows a material improvement. |
| Reliability and reproducibility | Ashley, reviewed by Paweł | Turn measured M5 failures into targeted regression checks and document invocation, inputs and package versions. Prioritize a verified clean run and traceability. Keep any solver-version experiment outside the core benchmark unless its outputs can be reproduced and separately reviewed. |

**M6 handoff from M5.** Start from the exact submitted commit, protocol hash, final report and slide sources, compact result bundle, data and model identifiers, and receipt. Add a short list of supported findings, claims to revisit, known failure cases and remaining work with owners. If fixes alter an M5 number, include the old and new values with their corresponding denominators and explain the cause in the final report.

**Definition of done for M6.** Feedback and carryover have an evidenced outcome or an explicit limitation. A clean rerun and final result bundle support every reported claim. The final report, editable source, figures, deck and speaker notes agree. The repository instructions reproduce the required checks, the four-person rehearsal and offline fallback have passed, and the final submission receipt and defence materials are available to the team.
