# Milestone 5 plan for Valentine on messy Kaggle tables

**Submission target: 14 December 2026.** Deliver a second round of results, a seven-section technical report draft, a presentation, a reproducible repository entry point, and an updated Kanban board. Use the M4 experiments to ask when format cleanup helps. Use the Olist Portuguese–English case to test whether multilingual embeddings can recover translations that exact value overlap misses.

## 1. Questions and starting evidence

| Question | Evidence to produce |
| --- | --- |
| Does NormalisedComa’s recovery advantage repeat across sampled and corrupted versions of the same tables? | Paired comparisons with Valentine COMA and Jaccard at L0–L4, with cumulative L2 Recovery@1 as the primary comparison. |
| Which preprocessing steps explain any change? | A matched comparison against the same matcher with every cleanup switch disabled, four leave-one-out ablations, and a pair-level analysis of Instacart `products`/`aisles`. |
| Can the model retrieve the English equivalents of Portuguese product categories? | Label-level retrieval on the Olist translation table, followed by a column-level diagnostic if embeddings improve retrieval over the lexical baselines. |

In M4, NormalisedComa led COMA **51.4% to 48.6%** on cumulative L2 Recovery@1 when each table pair received equal weight. COMA recovered **9 of 18** documented correspondences and NormalisedComa recovered **8 of 18** when each correspondence received equal weight. Disabling numeric cleanup reduced the pair-weighted score by **8.3 percentage points**, all from `products`/`aisles`. Keep both averaging rules visible and check whether that pair still accounts for the effect. [M4 results](extension.md#m4-matcher-evaluation)

## 2. Paired robustness benchmark

### Reproduce and specify the runs

1. **Reproduce M4 with seed 42.** Use the locked environment, the registered dataset versions, and the original protocol. Write into a temporary output directory. Expect 420 successful rows per mode across 12 pairs, five levels, and seven matchers. Compare row identities and scores against the checked-in results, omitting timing from equality checks. Investigate any mismatch before using M4 as the reference. [M4 results and commands](extension.md#m4-matcher-evaluation)
2. **Write a versioned M5 protocol.** Start from v1 and record its checked-in provisional status. Declare the 12 table pairs, one-sided L0–L4 ladder, both modes, 5,000-row cap, 1,000-distinct-value cap, metrics, exclusions, and tie handling before inspecting the new results. Isolated corruption starts each level from the sampled input. Cumulative corruption applies that level and every earlier level in order. [Original protocol](../evaluation/protocol.yaml) · [Corruption ladder](../corruption/ladder.yaml)
3. **Use ten proposed seeds: 42–51 inclusive.** For each seed, record the effective row-sampling, corruption, and distinct-value sampling seeds. Use the same seed value for those three stages and the same sampled and corrupted tables across matchers within a run. The current runner passes the protocol seed to sampling and corruption and reads the extension’s distinct-value seed separately. Record pairs that use a fixed row slice. [Benchmark runner](../src/swsn/run_benchmark.py) · [Pair benchmark](../src/swsn/benchmark.py)
4. **Run eight configurations on the core grid.** Use COMA with instances enabled, Jaccard, full NormalisedComa, each of the four leave-one-out variants, and NormalisedComa with all four cleanup switches off. Keep the name score, Jaccard scorer, weights, distinct-value cap, and candidate filtering the same in the full and all-cleanup-disabled configurations. The existing CSVs give the first seven configurations. With the eighth, the planned grid is **9,600 run records** across all seeds and modes, including any failed runs. [Matcher configuration](../src/swsn/extension/config.py) · [Matcher scoring](../src/swsn/extension/matcher.py)
5. **Run a two-pair pilot before launching the grid.** Use Instacart `products`/`aisles` and the Olist translation pair. Check repeatability, orientation, rename remapping, runtime, and output keys. Write one result row per `(seed, pair_id, mode, level, matcher)`. Include run status and error, row and candidate counts, ground-truth counts, trap counts, and elapsed time. Save the commands, versions, dataset checksums, and protocol with the M5 output. Record skipped or missing combinations explicitly.

Run the reproduction from the repository root after the existing data and environment setup. [Dataset setup](../data/README.md)

```bash
m4_reproduction_dir=$(mktemp -d)
uv run python -m swsn.run_benchmark --extension \
  --protocol evaluation/protocol.yaml --datasets olist instacart \
  --modes attribution cumulative --out "$m4_reproduction_dir"
```

Run the M5 grid in seed order and save each completed seed so interrupted runs can resume. If the pilot shows that ten seeds exceed the available runtime, complete both modes for 42–46 first and report the exact seed coverage. Exclude the separate M4 reproduction from the M5 summaries.

### Metrics and caveats

- **Summarize paired differences.** For each seed and comparison, compute Recovery@1 differences over common successful pairs. Give the mean paired difference, the observed range across seeds, and the count of positive, zero, and negative seed-level differences. Report the pair-weighted average and the correspondence-weighted average with their denominators. Compare both datasets, show the `products`/`aisles` difference directly, and include a sensitivity check with that pair omitted. The seed range describes variation under this benchmark’s sampling and corruption on two fixed datasets.
- **Show where recovery changes.** Publish S1–S3 hits and denominators, plus S4 false hits and the number of annotated traps available in each evaluated slice. Treat an empty stratum as unavailable. Verify that both positive matches and traps use the corrupted source column names before scoring. Check tie handling and flag each `k` separately when the target column count is `≤ k`, so a Recovery@3 flag cannot exclude a valid Recovery@1 result. Retain full rank and returned-status detail for the translation pair. [Current ranking and summaries](../src/swsn/benchmark.py) · [Olist annotations](../ground_truth/gt/olist.csv)
- **Cover the protocol’s secondary metrics.** The current M4 CSVs expose Recovery@1/@3, precision, recall, F1, trap hits, and timing. Retain ranked predictions to compute Precision@top 10%, MRR, and recall at ground-truth size, and to produce the one-to-one results alongside raw output. Record actual sample sizes and exclude warm-up from timings. Give any unavailable metric or output an explicit explanation in the draft. Use raw output for the headline and for the translation case, where one source legitimately matches two targets. [Protocol metrics and reporting](../evaluation/protocol.yaml)
- **Verify that L4 changes inputs.** Record changed cells or distinct values per operator and affected table column. For cumulative L4, measure the additional change relative to L3. Check whether any operation invalidates a correspondence and record the count. Interpret the negative control in light of measured coverage and keep opaque category recoding distinct from text substitutions. [L4 operators](../corruption/ladder.yaml)
- **Recheck DistributionBased separately.** Reproduce the prior solver invocation and variable-parsing errors on the pinned environment, recording the exact inputs, command, versions, and outcome. If a broader rerun succeeds only on some pairs, report its coverage and the failure counts. Keep unavailable results out of paired comparisons and document the denominator. [Failure history](findings.md)

## 3. Portuguese and English category matching

### Label retrieval experiment

Use the registry-pinned Olist `product_category_name_translation.csv`. It contains **71 data rows** with unique values in each language. Read it with UTF-8 BOM handling. Use the Portuguese and English columns as two independent vocabularies and retain the row mapping only for scoring. [Dataset registry](../data/datasets.yaml) · [Olist schema](../ground_truth/schema/olist.yaml)

1. **Prepare the labels.** Preserve the original strings for output. Replace underscores with spaces and collapse whitespace before encoding. Keep accents, and apply the same preparation to the lexical baselines. For example, prepare `beleza_saude` as `beleza saude` and `health_beauty` as `health beauty`.
2. **Encode with a pinned `intfloat/multilingual-e5-small` revision.** Prefix both languages with `query: `, encode once per distinct label, and normalize the vectors. Multiply the two normalized embedding matrices to get the cosine scores. Keep the diagnostic runnable on CPU with an optional dependency group and record the model revision and package versions. [Multilingual E5 model card](https://huggingface.co/intfloat/multilingual-e5-small) · [Multilingual E5 technical report](https://arxiv.org/abs/2402.05672)
3. **Rank every English label for each Portuguese query.** Use exact normalized equality and RapidFuzz `fuzz.ratio` as lexical baselines. Break score ties by English label in lexical order, report ties, and count exact-match queries with zero candidates as misses. Record each correct label’s rank, the winning label and score, and the score gap. Shuffle the input vocabularies independently in a check so aligned rows cannot supply the answer.
4. **Report top-1 count out of 71, Recall@3, and mean reciprocal rank.** Give each category equal weight. Include representative hits and misses with the suggested label and the known translation. The pinned mapping supports an Olist case study. Keep the model and scoring choices fixed for that comparison.

### Column-level follow-up

Proceed if E5 beats both lexical baselines on top-1 retrieval. Use the same seed-42 Olist product sample and candidates for NormalisedComa and the embedding variant at L0, with cumulative L2 as a follow-up. Take distinct category values from each candidate column independently. Score each column pair by averaging the best cosine similarity for each value in both directions, then averaging those two directional scores. Return zero for an empty value set and clip negative cosine scores to zero so the score is in `[0, 1]`.

For this diagnostic, apply the semantic score to the selected category columns and keep Jaccard for other columns. Use `max(Jaccard, semantic_score)` as the experimental instance signal and retain the existing name score, 50/50 blend, and median-positive candidate filter. Record the two component scores, the combined score before filtering, the returned status, and the rank of both mapped targets. Set the scoring rule before inspecting the column-level results. [NormalisedComa implementation](../src/swsn/extension/matcher.py)

Both the Portuguese join key and the English category column are documented matches for the same source column. The English column can become retrievable without displacing the Portuguese column at rank 1. Report whether each candidate survives filtering and where it ranks. Recovery@2 on this two-column target measures inclusion. To check for false semantic matches, add a labeled case-study run with an unrelated text category column as a distractor and inspect its score and rank. If lexical retrieval wins, include the label-level failure cases and the baseline column ranks. If the column test is inconclusive, include both variants’ scores and ranks with the distractor result. [Documented Olist matches](../ground_truth/gt/olist.csv)

## 4. Report, presentation, and repository

| Report section | Draft content |
| --- | --- |
| 1. Introduction | State the schema-matching problem and introduce the repeated benchmark, ablations, and translation case study. |
| 2. Related work | Connect COMA and Valentine to the matcher design, data-cleaning work to the formatting rules, and multilingual E5 to the category experiment. Verify the cited titles, venues, years, and DOI or publisher URLs. |
| 3. Datasets | Describe Olist and Instacart, their provenance and sampling, the 12 pair definitions, ground-truth strata, and the 71-label diagnostic. |
| 4. Method | Explain the schema score, canonical value overlap, candidate filter, and ablation switches. Describe the embedding experiment and its inputs. |
| 5. Evaluation strategy | Explain the two ladder modes, paired seeds, averaging rules, candidate limits, comparison set, and translation retrieval metrics. |
| 6. Outcomes and conclusions | Give the paired comparison and ablation results, the stratum breakdown, and the translation outcome. State which claims hold for these datasets and which questions remain for M6. |
| 7. Figures and tables | Include a pipeline diagram, the cumulative recovery plot, a per-pair ablation view, a stratum table, and a compact retrieval results table. Give each figure its sample sizes, averaging rule, and mode. |

Reuse the report figures in the presentation. A short deck can cover the question and pipeline, the M4 starting result, repeated-seed recovery, the ablation and strata, Portuguese–English retrieval, and the conclusions. Keep the draft PDF and its editable source, the presentation, and vector figures under `reports/`. Put commands and artifact links in an M5 section of the README. [Working bibliography](literature.md) · [M4 submission structure](../README.md)

Store the M5 protocol, summaries, and run manifest under `evaluation/m5/`. The repository currently ignores new CSVs by default. Add a narrow exception for any M5 result CSVs selected for submission, or use a documented regeneration command and track the summary tables. Follow the existing dataset download instructions for the raw files. Verify the README instructions from a fresh checkout or another team member’s environment and give Kanban tasks a named owner, due date, and link to their output. [Repository ignore rules](../.gitignore) · [Dataset setup](../data/README.md)

## 5. Schedule and submission checks

The proposed assignments use the earlier M5 task split. Confirm ownership on the board at kickoff. The draft assembly target leaves two days for review before the 14 December submission.

| Target | Owner | Output |
| --- | --- | --- |
| 2 Dec | Ashley Jurga | Seed-42 reproduction, versioned protocol, pilot, and seeded-run manifest. |
| 3 Dec | Jakub Laskowski | S3 rank diagnostic and per-metric degeneracy checks. |
| 5 Dec | Jakub Górniak | DistributionBased reproduction and documented run coverage. |
| 7 Dec | Paweł Laszczyk | Paired run grid and ablation results in both ladder modes, with L4 change counts. |
| 8 Dec | Jakub Laskowski | Stratum tables, averaging sensitivity, and Olist label-retrieval results, with Ashley coordinating the embedding run. |
| 9–10 Dec | Paweł Laszczyk and Jakub Górniak | Method and evaluation text, findings and limitations, plus the column-level follow-up if the retrieval result supports it. |
| 12 Dec | Ashley Jurga | Integrated report PDF, editable source, deck, and README links. |
| 13–14 Dec | Whole team | Reproduce key results, check citations and figures, rehearse, and confirm submission links and Kanban status. |

Before submission, check that both run modes cover the intended grid or have explicit missing-run reasons, every headline number can be traced to a saved result, and the report and slides agree on denominators. Verify that the draft contains all seven sections, at least one pipeline figure, and the cited bibliography. The core benchmark and report can be completed while the embedding diagnostic runs. The label-level results are sufficient to include the case study if the column-level follow-up is inconclusive or runs past the draft cutoff.
