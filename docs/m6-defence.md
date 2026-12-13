# M6 defence and offline kit

Download the [report PDF](../reports/m6/report.pdf), [PowerPoint with notes](../reports/m6/deck.pptx), and [slide PDF](../reports/m6/deck.pdf). Keep this page, the [evidence index](m6-status.md#evidence-index), and the [compact results](../evaluation/m5/v3/) with the PDFs in a local copy of the repository. Use the slide PDF and this page for handoffs if the PowerPoint is unavailable.

| Slides | Presenter | What to cover |
| --- | --- | --- |
| 1 | Ashley | State the schema matching question. Hand off to Paweł for the benchmark design. |
| 2–3 | Paweł | Explain sampling, direction, both corruption modes and the matcher. Hand off to Laskowski for weighting. |
| 4 | Laskowski | Explain why pair and correspondence weighting yield different answers. Hand back to Paweł for the ablation. |
| 5 | Paweł | Use the three affected pairs to explain the numeric effect. Hand off to Laskowski for translation. |
| 6 | Laskowski | Cover the two shuffle controls and the separate column-ranking case. Hand off to Górniak for limits. |
| 7 | Górniak | Explain what changes when the analysis excludes cases with ambiguous source headers. Hand back to Ashley. |
| 8 | Ashley | Close on the numeric-cleanup result, the benchmark limits and the reproduced evidence. |
| 9–12 | All presenters | Use the appendix for questions on denominators, controls, diagnostics and reproduction. |

## Backup answers

- **Why did the M4 lead over COMA shrink?** M4 used seed 42. Over ten draws, the cumulative L2 pair-weighted mean difference is +0.6 points and the per-seed range spans −23.6 to +22.2 points. Equal weight per correspondence yields −8.9 points. [Paired differences](../evaluation/m5/v3/paired_differences.csv)
- **What does COMA parity establish?** With the COMA scorer, bidirectional selection and all cleanup off, the control returned the same ranked output over 1,200 keys. The full matcher also changes scoring and selection. Its four leave-one-out comparisons measure cleanup within NormalisedComa. [Parity checks](../evaluation/m5/v3/coma_parity_check.csv)
- **How are small candidate sets and traps handled?** Recovery@1 is ineligible when the target has fewer than two columns. Recovery@3 is flagged at three or fewer. S4 is annotated as negative. Duplicated source headers are recorded as ambiguous, and missing strata remain unavailable. [Denominators](../evaluation/m5/v3/denominators.csv) · [Strata](../evaluation/m5/v3/strata.csv)
- **Does header ambiguity affect the comparison?** Excluding the 53 of 120 cumulative-L2 cases with an ambiguous positive changes the pair-weighted NormalisedComa difference from +0.6 to +5.6 points against COMA and from +8.2 to +1.2 against Jaccard. The numeric-cleanup effect changes from +3.5 to +2.7 points. The subset answers a narrower question about cases without ambiguous positives. [Sensitivity evidence](../evaluation/m6/header_sensitivity.csv)
- **Can the embedding find the schema match?** E5 returns the right English label first for 60/71 Portuguese queries. In column ranking, the English category stays second at L0 and third at cumulative L2. At L0 the payment-type distractor scores .85 against .91 for the true target. [Label and column outputs](../evaluation/m5/v3/diagnostics/)
- **Would a third dataset settle generalisation?** It would test transfer to one additional dataset under a documented selection and sampling scheme. The current two samples support claims about their fixed pairs and declared corruption. [Protocol](../evaluation/m5/protocol.yaml)

## Rehearsal record

The plan targets 8 January 2027 for a four-person rehearsal in Europe/Warsaw. Ashley records the confirmed time slot, total timed duration, attendees, file revisions, offline PPTX/PDF playback and clean smoke check in #25. Log each blocking finding with a fix owner and retest outcome. The intended hardware and the course time limit still need confirmation. [Rehearsal issue](https://github.com/AER00/SWSN-project/issues/25)

Górniak verifies each presenter can open the same offline bundle. Ashley records the actual submission receipt and revision, with Paweł as backup submitter. [Defence kit issue](https://github.com/AER00/SWSN-project/issues/27) · [Submission issue](https://github.com/AER00/SWSN-project/issues/26)
