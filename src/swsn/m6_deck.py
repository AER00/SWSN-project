"""Generate the editable M6 deck and the print source for its offline copy."""

from __future__ import annotations

import argparse
from html import escape
from pathlib import Path

import pandas as pd

from . import m5_deck
from .m5_report import ablation_pairs_figure, recovery_figure

SLIDES = [
    {
        "title": "Valentine on messy Kaggle tables",
        "subtitle": "Schema matching under controlled corruption",
        "bullets": ["SWSN 2026/27 · Ashley Jurga, Paweł Laszczyk, Jakub Laskowski, Jakub Górniak"],
        "style": "title",
        "speaker_notes": (
            "Ashley. Schema matching asks which columns describe the same thing. "
            "We test how table noise affects this decision and when cleanup helps. "
            "Paweł will explain the inputs and how we vary corruption."
        ),
    },
    {
        "title": "From documented pairs to ranked candidates",
        "bullets": [
            "Eight Olist pairs and four Instacart pairs with documented ground truth.",
            "Sample both tables by shared keys where available. Prior/train is a disjoint split.",
            "Apply L0–L4 to source A. Rank clean target B in attribution and cumulative modes.",
            "Eight matcher configurations across ten seeds give 9,600 run keys.",
        ],
        "speaker_notes": (
            "Paweł. Two unkeyed pairs use fixed head slices. Explain source-to-target orientation "
            "and the difference between applying each level independently and accumulating levels. "
            "NormalisedComa combines COMA's name score with Jaccard over canonical values. "
            "The parity control uses the standard COMA scorer and selector with cleanup disabled."
        ),
    },
    {
        "title": "Recovery@1 across corruption levels",
        "figure": "recovery",
        "note": "Each line gives the seed mean. Shading spans the observed seed range.",
        "speaker_notes": (
            "Paweł. Left is cumulative. Right is attribution. Stress that shading describes the "
            "ten draws. Point out that the three matchers respond differently as noise accumulates. "
            "Laskowski will explain how the paired comparison depends on weighting."
        ),
    },
    {
        "title": "The COMA comparison changes with weighting",
        "table": [
            ["Cumulative L2", "Equal weight per pair", "Equal weight per correspondence"],
            ["NormalisedComa − COMA", "+0.6 pp", "−8.9 pp"],
            ["NormalisedComa − Jaccard", "+8.2 pp", "+2.2 pp"],
        ],
        "bullets": [
            "Against COMA, the seed differences span −23.6 to +22.2 points.",
            "Against Jaccard, the pair-weighted difference is positive in nine of ten seeds.",
        ],
        "speaker_notes": (
            "Laskowski. A pair with one positive has the same pair weight as a pair with "
            "three positives. Correspondence weighting gives the second pair three times "
            "the weight. Use 12 pairs and 18 correspondences per seed. Raw retrieval per "
            "source column and one-to-one assignment are available as separate summaries. "
            "Hand back to Paweł for the numeric rule."
        ),
    },
    {
        "title": "Numeric cleanup moves eight pair-seed cells",
        "figure": "ablation",
        "note": "Cumulative L2. Full NormalisedComa minus the variant with a cleanup rule disabled.",
        "speaker_notes": (
            "Paweł. The mean numeric effect is +3.5 points across 120 cells, and +1.1 points "
            "without products/aisles. Show the negative cell in prior/train. The parity control "
            "matches COMA in 1,200 runs. The full matcher also changes scoring and selection. "
            "Laskowski will cover the separate translation experiment."
        ),
    },
    {
        "title": "Translation retrieval and schema matching",
        "table": [
            ["Label retrieval method", "Top-1 / 71", "Top-3 / 71", "MRR"],
            ["Exact equality", "7", "7", ".099"],
            ["RapidFuzz", "41", "48", ".649"],
            ["multilingual-e5-small", "60", "65", ".887"],
        ],
        "bullets": [
            "Mapping-preserved shuffle gives identical ranks. Mapping-destroyed E5 gives 0/71.",
            "The English column ranks second at L0 and third at cumulative L2 with either scorer.",
        ],
        "speaker_notes": (
            "Laskowski. Explain 71 queries against 71 English labels. The mapping-preserved "
            "control probes dependence on ordering, and the mapping-destroyed control changes "
            "which label earns credit. The payment-type distractor scores .85 versus .91 for "
            "the true target at L0. Pass to Górniak for diagnostic coverage and limits."
        ),
    },
    {
        "title": "What the benchmark supports",
        "bullets": [
            "The COMA comparison depends on weighting and seed. Numeric cleanup helps selected pairs.",
            "At cumulative L2, 53 of 120 pair-seed cases had an ambiguous positive.",
            "On the other 67, the pair-weighted lead was +5.6 pp over COMA and +1.2 over Jaccard.",
            "The numeric cleanup effect was +2.7 points on that subset, versus +3.5 overall.",
        ],
        "speaker_notes": (
            "Górniak. The full-grid pair-weighted leads were +0.6 points over COMA and +8.2 over "
            "Jaccard. Filtering whole cases removes 93 of 180 positives and changes the mix "
            "of pairs. Treat the subset as a sensitivity check. Under correspondence weighting, "
            "the subset differences are +0.6, −0.7 and +2.4 points for COMA, Jaccard and numeric "
            "cleanup, respectively. See header_sensitivity.csv. Hand back to Ashley."
        ),
    },
    {
        "title": "Reproduce the evidence",
        "bullets": [
            "Use the locked environment and verify the Olist and Instacart data checksums.",
            "Run seed 42, then the ten-seed grid. Verify the keys, COMA parity and summaries.",
            "Use the evidence index to trace figures, metrics and diagnostic denominators.",
        ],
        "speaker_notes": (
            "Ashley. Point to the M6 runbook and show that the benchmark command writes to a "
            "separate directory. Have the offline PDF ready if the deck cannot open. Invite "
            "questions and use the appendix to route them."
        ),
    },
    {
        "title": "Appendix · Denominators and controls",
        "bullets": [
            "Recovery@1 includes 12 pairs and 18 positives per seed at cumulative L2.",
            "Top-3 is flagged degenerate when the clean target has three or fewer columns.",
            "S4 is a negative trap. Empty strata are reported as unavailable.",
            "The COMA-parity run verifies candidate identity, order, scores and run results.",
        ],
        "speaker_notes": (
            "Appendix for questions. Cite strata.csv, denominators.csv, one_to_one_metrics.csv, "
            "coma_parity_check.csv and the raw per-seed outputs identified in the runbook."
        ),
    },
    {
        "title": "Appendix · Sampling and ablations",
        "bullets": [
            "Sample up to 5,000 distinct join keys and keep all rows for those keys.",
            "Sample prior/train independently. Use fixed head slices for two unkeyed pairs.",
            "Turn off one rule at a time: case/punctuation, dates, numeric/units or sentinels/nulls.",
            "The COMA-parity scorer checks candidate equivalence across all 1,200 control keys.",
        ],
        "speaker_notes": (
            "Paweł. Refer to protocol.yaml for the ladder order, caps and matcher settings. "
            "Partial recovery in a pair with multiple positives contributes a fraction."
        ),
    },
    {
        "title": "Appendix · Translation and coverage",
        "bullets": [
            "E5 scores 71 queries against 71 labels. Ties use target-label lexical order.",
            "The payment-type distractor scores .85 versus .91 for the true category at L0.",
            "L4 recodes opaque categories. No correspondence newly fell below .5 overlap.",
            "DistributionBased succeeded on 9 of 12 pairs. Olist payments, items and customers failed.",
        ],
        "speaker_notes": (
            "Laskowski and Górniak. Separate retrieval ground truth from schema ground truth. "
            "For the L4 overlap audit, 12 of 18 positives are measurable and six have "
            "ambiguous source names. The split diagnostic now uses 53,018 target rows."
        ),
    },
    {
        "title": "Appendix · Reproduction outputs",
        "bullets": [
            "Per seed and mode: results, ranked predictions and the version manifest.",
            "Grid verification accounts for all 9,600 declared keys before summarising.",
            "The evidence index connects metrics and figures to their source and denominator.",
        ],
        "speaker_notes": (
            "Ashley. Use docs/m6-status.md for verified commands and evaluation/m6 for "
            "the comparison. The raw M5 grid was not tracked, so historical comparison "
            "uses the available summaries and manifests."
        ),
    },
]

PRINT_TEMPLATE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><title>Valentine on messy Kaggle tables</title>
<style>
@page { size: 13.333in 7.5in; margin: 0 }
* { box-sizing: border-box }
body { margin: 0; font: 22pt Arial, sans-serif; color: #172b3a }
section { height: 7.5in; padding: .5in .8in; border-top: .09in solid #006c66;
          break-after: page }
section:last-child { break-after: auto }
section.title { padding-top: 2in }
h1 { margin: 0 0 .35in; font-size: 34pt }
img { width: 100%; max-height: 4.7in; object-fit: contain; display: block }
li { margin-bottom: .28in }
table { width: 100%; border-collapse: collapse; font-size: 19pt }
td, th { text-align: left; padding: .14in; border-bottom: 1px solid #b7c6c2 }
th { color: white; background: #006c66; print-color-adjust: exact }
.note { font-size: 15pt; color: #435a69 }
</style>
"""


def print_source(path: Path, figures: Path) -> None:
    pages = []
    for slide in SLIDES:
        slide_class = escape(slide.get("style", ""))
        parts = [f'<section class="{slide_class}"><h1>{escape(slide["title"])}</h1>']
        if "subtitle" in slide:
            parts.append(f'<p>{escape(slide["subtitle"])}</p>')
        if "figure" in slide:
            filename = {"recovery": "m5_recovery.svg", "ablation": "m5_ablation_pairs.svg"}
            src = (figures / filename[slide["figure"]]).resolve().as_uri()
            parts.append(f'<img src="{src}" alt="{escape(slide["title"])}">')
        if "table" in slide:
            parts.append("<table>")
            for index, row in enumerate(slide["table"]):
                tag = "td" if index else "th"
                cells = "".join(f"<{tag}>{escape(value)}</{tag}>" for value in row)
                parts.append(f"<tr>{cells}</tr>")
            parts.append("</table>")
        if "bullets" in slide:
            items = "".join(f"<li>{escape(text)}</li>" for text in slide["bullets"])
            parts.append(f"<ul>{items}</ul>")
        if "note" in slide:
            parts.append(f'<p class="note">{escape(slide["note"])}</p>')
        pages.append("\n".join(parts + ["</section>"]))
    path.write_text(PRINT_TEMPLATE + "\n".join(pages) + "\n</html>\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("reports/m6"))
    parser.add_argument("--print-source", type=Path, required=True)
    args = parser.parse_args(argv)
    figures = args.out / "figures"
    runs = pd.read_csv(args.results / "all_runs.csv")
    recovery_figure(runs, figures / "m5_recovery.svg")
    ablation_pairs_figure(runs, figures / "m5_ablation_pairs.svg")
    m5_deck.build(args.out / "deck.pptx", args.results, slides=SLIDES)
    print_source(args.print_source, figures)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
