# Valentine on messy Kaggle tables

We’re testing how well [Valentine](https://delftdata.github.io/valentine/) finds columns that mean the same thing in different tables. For example, an order ID can have a different name or format in an orders table and a payments table. Our starting point is COMA, which compares both column names and cell values. We built a version called NormalisedComa that cleans up common differences in cell values before comparing them.

This is our SWSN 2026/27 course project. We use [Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and [Instacart](https://www.kaggle.com/datasets/psparks/instacart-market-basket-analysis) because their documentation gives us known column relationships to check our matches against.

## Milestone 6 release candidate

- [Final report PDF](reports/m6/report.pdf) and [editable source](reports/m6/report.html)
- [Defence PowerPoint](reports/m6/deck.pptx) with speaker notes and [offline slide PDF](reports/m6/deck.pdf)
- [Rerun evidence, claim index and reproduction commands](docs/m6-status.md) and [defence kit](docs/m6-defence.md)

## Milestone 3 submission

- [Tools and method choices](docs/tools.md) explains what we used and why we started with COMA.
- **Introductory notebooks** cover [Valentine](notebooks/tool_valentine.ipynb), [kagglehub](notebooks/tool_kagglehub.ipynb), [RapidFuzz](notebooks/tool_rapidfuzz.ipynb), and [PyYAML](notebooks/tool_pyyaml.ipynb). The notebooks include their outputs.
- [Preprocessing demo](docs/extension.md#m3-preprocessing) shows what changes before and after normalisation using Olist values. The [preprocessing code](src/swsn/extension/canonicalise.py) handles missing-value markers, date formats, numbers and unit labels, and text formatting.
- [Kanban board](https://github.com/users/AER00/projects/2/views/1) and [M3 issues](https://github.com/AER00/SWSN-project/milestone/1) show who took each task and its target date. The course brief lists 16 November and the GitHub milestone lists 23 November.

## Milestone 4 submission

- [Presentation (PowerPoint)](reports/Valentine_M4_deck.pptx)
- [First results and how to reproduce them](docs/extension.md#m4-matcher-evaluation)
- [Matcher comparison](reports/figures/m4_recovery.svg) and [numeric normalisation ablation](reports/figures/m4_numeric_ablation.svg)
- [Implementation](src/swsn/extension), [benchmark results](evaluation/m4), and [M4 Kanban tasks](https://github.com/AER00/SWSN-project/milestone/2)

## Milestone 5 submission

- [Report draft (PDF)](reports/milestone5-report.pdf) and its [editable source](reports/milestone5-report.html).
- [M5 presentation (PowerPoint)](reports/M5%20%C2%B7%20Valentine%20on%20messy%20Kaggle%20tables.pptx) and [presenter notes](docs/m5-presentation.md).
- [Repeated-seed benchmark and Portuguese–English retrieval](docs/m5.md) explains the ten-seed design, the paired comparison rules, and the translation experiment.
- [M5 finish plan](docs/M5-finish-plan.md) records the no-cleanup COMA-equivalence correction (done) and the remaining review/submission gates.
- [M5 protocol](evaluation/m5/protocol.yaml) — v3; [v2](evaluation/m5/protocol_v2.yaml) is preserved. v3 changes only the all-cleanup-off control, which now reproduces Valentine COMA ([parity check](evaluation/m5/v3/coma_parity_check.csv)).
- [v3 evidence and provenance](evaluation/m5/v3/PROVENANCE.md) — grid check, summaries, diagnostics and an [index of every reported number](evaluation/m5/v3/headline_evidence.csv).
- [Isolated corrected pilot](evaluation/m5/pilot_v2) covers three pairs at seed 42 in both modes.
- [Historical M4 reproduction](evaluation/m5/m4_reproduction_check.csv) confirms exact identity and shared-score equality.
- [Summary tables](evaluation/m5/v3) — matcher means, strata, paired differences, secondary metrics; [diagnostics](evaluation/m5/v3/diagnostics) — L4 audit, DistributionBased, translation controls and column follow-up.
- [Repeated-seed recovery](reports/figures/m5_recovery.svg) and [per-pair ablation](reports/figures/m5_ablation_pairs.svg).

```bash
uv run python -m swsn.m5 grid        # ten seeds into evaluation/m5/v3, resumable
uv run python -m swsn.m5 verify      # 9,600 keys under one protocol hash
uv run python -m swsn.m5 parity      # all-cleanup-off control vs Valentine COMA
uv run python -m swsn.m5 summarize   # summary CSVs and headline_evidence.csv
uv run python -m swsn.m5_report      # figures
uv run --extra embedding python -m swsn.translation   # 71-label retrieval
```

## Run the notebooks

Install [uv](https://docs.astral.sh/uv/) and Make, then run these commands from the repository root. The setup uses Python 3.13 and fetches the language data that Valentine needs. The Valentine notebook uses Olist, while the kagglehub notebook downloads a small public dataset and checks it against the version and checksum in our registry.

```bash
make setup
uv run python -m swsn.download --only olist
uv run jupyter nbconvert --to notebook --execute --inplace \
    notebooks/tool_valentine.ipynb notebooks/tool_kagglehub.ipynb \
    notebooks/tool_rapidfuzz.ipynb notebooks/tool_pyyaml.ipynb
```

For the full analysis, run `make data` to fetch the datasets, `make eda` to run all notebooks, and `make test` to run the tests. `make triage` checks which datasets meet our criteria. `make bench` runs the baseline benchmark and `make figures` regenerates the plots.

The raw CSVs are kept locally. The [dataset registry](data/datasets.yaml) lists the versions, checksums, and licences. The [data README](data/README.md) explains where to put the files if you need to download them manually.

## How we test the matchers

We take the same table pairs and add different kinds of noise, from renamed headers to changed number formats and category labels. We track the known matches through these changes. Recovery@1 measures how often a documented match ranks first for its source column. We also break down the results by match type, since easy ID matches can dominate the overall score.

In the baseline benchmark, COMA’s average Recovery@1 fell from 0.958 on the original tables to 0.542 after header changes. Jaccard dropped from 0.708 after header changes to 0.403 when we also changed value formats. The [M2 report](reports/milestone2-eda.pdf) covers the data, plots, and limitations. Our [first M4 results](docs/extension.md#m4-matcher-evaluation) compare NormalisedComa with COMA and Jaccard and show what happens when we switch off each cleaning step.

## Where things are

| Folder | Contents |
|---|---|
| `notebooks/` | Exploratory analysis (00–06) and the four M3 tool demos |
| `src/swsn/` | Data loading, analysis, and benchmark code. The matcher and its preprocessing are in `extension/`. |
| `corruption/` and `ground_truth/` | Noise settings and documented column matches |
| `evaluation/` | Evaluation settings and benchmark results |
| `reports/` and `docs/` | M2 report, figures, method notes, and references |
