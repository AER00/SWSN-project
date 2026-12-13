"""Generate the editable M6 deck and the print source for its offline copy."""

from __future__ import annotations

import argparse
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

from .m5_report import ablation_pairs_figure, recovery_figure

INK = "152D2C"
MUTED = "445D59"
TEAL = "086E62"
PAPER = "F6F8F5"
WHITE = "FFFFFF"
PALE = "E2F0EA"
LIGHT = "BDE6D7"

SLIDES = [
    {
        "title": "Valentine on messy Kaggle tables",
        "context": "SWSN 2026/27 · MILESTONE 6",
        "cover": True,
        "subtitle": "When does cleaning values help match columns across messy tables?",
        "note": "Ashley Jurga · Paweł Laszczyk · Jakub Laskowski · Jakub Górniak",
        "speaker_notes": (
            "Ashley. A column can describe the same thing even when its header or value format "
            "changes. Start with the question of when cleaning helps recover that relationship. "
            "Paweł will explain how we tested it."
        ),
    },
    {
        "title": "How we tested the matchers",
        "context": "BENCHMARK DESIGN",
        "cards": [
            ("Documented pairs", "8 Olist pairs and 4 Instacart pairs. Sample on shared keys where available."),
            ("Controlled corruption", "Apply L0–L4 to source A. Keep target B clean. Run levels alone and cumulatively."),
            ("Ranked recovery", "Check whether the documented target ranks first for each source column."),
        ],
        "callout": "12 pairs × 5 levels × 2 modes × 8 configurations × 10 seeds = 9,600 runs",
        "note": "Within each seed, all matchers receive the same sampled and corrupted inputs.",
        "speaker_notes": (
            "Paweł. Two unkeyed pairs use fixed head slices. Instacart prior/train is an independent "
            "disjoint split. NormalisedComa combines COMA’s name score with Jaccard over canonical "
            "value sets. The COMA parity control uses the standard COMA scorer and selector with "
            "cleanup disabled. The grid consists of repeated runs on the same twelve pairs."
        ),
    },
    {
        "title": "Recovery drops as noise accumulates",
        "context": "RECOVERY@1 BY CORRUPTION LEVEL",
        "figure": "recovery",
        "note": "Equal weight per table pair. Shading spans the observed seed range.",
        "speaker_notes": (
            "Paweł. Recovery@1 is the share of documented matches whose target ranks first for "
            "its source. Left is cumulative. Right applies one level at a time. L0 is clean, "
            "L1 changes headers, L2 changes value formats, L3 adds value noise, and the L4 audit "
            "observed category recoding. The bands show the ten seed draws. Laskowski explains "
            "the comparison at cumulative L2."
        ),
    },
    {
        "title": "The COMA ranking flips with weighting",
        "context": "CUMULATIVE L2 · CHANGE IN RECOVERY@1",
        "table": [
            ["NormalisedComa minus …", "Equal weight per pair", "Equal weight per match"],
            ["COMA", "+0.6 pp", "−8.9 pp"],
            ["Jaccard", "+8.2 pp", "+2.2 pp"],
        ],
        "cards": [
            ("Across seeds", "The pair-weighted COMA difference ranges from −23.6 to +22.2 points."),
            ("Across datasets", "NormalisedComa leads COMA on Instacart and trails on Olist under both weights."),
        ],
        "note": "12 table pairs and 18 documented matches per seed. pp = percentage points.",
        "speaker_notes": (
            "Laskowski. Equal weight per pair gives a pair with one positive the same weight "
            "as one with three. Equal weight per match gives the latter three times the weight. "
            "The pair-weighted comparison against Jaccard is positive in nine of ten seeds. "
            "Hand back to Paweł for the numeric rule."
        ),
    },
    {
        "title": "Numeric cleanup helped on selected pairs",
        "context": "CUMULATIVE L2 · RULE ABLATION",
        "cards": [
            ("Instacart products / aisles", "3 seeds improved. None worsened."),
            ("Olist customers / sellers", "2 seeds improved. None worsened."),
            ("Instacart prior / train", "2 seeds improved. 1 worsened."),
        ],
        "callout": "+3.5 pp across all pairs · +1.1 pp without Instacart products/aisles",
        "note": "8 of 120 pair-seed cases changed. Scoring and candidate selection were held fixed.",
        "speaker_notes": (
            "Paweł. The signed difference is full NormalisedComa minus the variant with one rule "
            "disabled, using the same scorer and selection. Numeric cleanup moves cases across "
            "three pairs. The other three rules each changed zero cases at cumulative L2. "
            "The COMA parity control "
            "matches COMA in 1,200 runs. The full matcher comparison also changes scoring and "
            "selection. Laskowski covers the separate translation experiment."
        ),
    },
    {
        "title": "E5 found labels. Column ranks stayed put.",
        "context": "OLIST · PORTUGUESE TO ENGLISH",
        "table": [
            ["Label retrieval", "Top-1 / 71", "Top-3 / 71", "MRR"],
            ["Exact equality", "7", "7", ".099"],
            ["RapidFuzz", "41", "48", ".649"],
            ["E5-small", "60", "65", ".887"],
        ],
        "side": ("English target rank", "L0: second with either scorer.\nCumulative L2: third with either scorer."),
        "callout": "Preserving the mapping kept the ranks. Destroying it dropped E5 top-1 to 0/71.",
        "note": "Model: multilingual-e5-small. Column ranks come from the separate distractor case.",
        "speaker_notes": (
            "Laskowski. Each Portuguese category is scored against 71 English labels. The "
            "mapping-preserved control tests ordering. The mapping-destroyed control changes "
            "which label earns credit. In the column case, the unrelated payment-type distractor "
            "scores .85 versus .91 for the true target at L0. Pass to Górniak for limits."
        ),
    },
    {
        "title": "Duplicate headers change the comparison",
        "context": "EXPLORATORY CHECK · CUMULATIVE L2",
        "table": [
            ["NormalisedComa minus …", "All 120 cases", "67 unambiguous cases"],
            ["COMA", "+0.6 pp", "+5.6 pp"],
            ["Jaccard", "+8.2 pp", "+1.2 pp"],
            ["Numeric cleanup off", "+3.5 pp", "+2.7 pp"],
        ],
        "callout": "53 cases had a documented match whose source header was ambiguous.",
        "note": "Pair-weighted means over ten seeds. The subset changes the mix of table pairs.",
        "speaker_notes": (
            "Górniak. After duplicate headers, the scoring key is the source header. The "
            "sensitivity check drops entire cases with ambiguous positives, leaving 87 of 180 "
            "positives. Under correspondence weighting the subset differences are +0.6, −0.7 "
            "and +2.4 points for COMA, Jaccard and numeric cleanup. The all-case analysis is "
            "the declared result. Hand back to Ashley."
        ),
    },
    {
        "title": "What we can conclude",
        "context": "FINDINGS ON OLIST AND INSTACART",
        "cards": [
            ("Numeric cleanup", "Improved average recovery at cumulative L2. A few pairs drive the gain."),
            ("COMA comparison", "The lead changes with dataset, weighting and the treatment of ambiguous headers."),
            ("Translation", "E5 retrieved 60 of 71 labels. Adding its score left the English column ranks unchanged."),
        ],
        "callout": "The clean rerun reproduced the archived summaries across all 9,600 run keys.",
        "note": "Reproduction commands and evidence index are in docs/m6-status.md.",
        "speaker_notes": (
            "Ashley. Close on the small, concentrated numeric-cleanup gain. The other results "
            "show where the conclusion depends on the task and benchmark. The rerun matched "
            "the archived summaries and all 1,200 COMA parity checks. Invite questions. Use "
            "the appendix to route questions to the experiment owner."
        ),
    },
    {
        "title": "What counts in the metrics?",
        "context": "APPENDIX · DENOMINATORS",
        "cards": [
            ("Recovery@1", "12 pairs and 18 documented positives per seed at cumulative L2."),
            ("Small target tables", "Flag Recovery@3 when the clean target has three or fewer columns."),
            ("Strata and traps", "S1, S2 and S3 provide 11, 6 and 1 positives per seed. S4 is a negative trap."),
            ("One-to-one assignment", "Report separately from the source-column rankings used for the headline."),
        ],
        "note": "Evidence: denominators.csv, strata.csv and one_to_one_metrics.csv.",
        "speaker_notes": (
            "Górniak. Recovery@1 requires at least two target columns. Empty strata are reported "
            "as unavailable. For raw rankings multiple source columns may nominate the same "
            "target. The separate one-to-one diagnostic assigns each column at most once."
        ),
    },
    {
        "title": "Which parts of the matcher changed?",
        "context": "APPENDIX · SAMPLING & ABLATIONS",
        "cards": [
            ("Shared-key pairs", "Sample up to 5,000 distinct join keys. Keep every row for those keys."),
            ("Split and unkeyed pairs", "Sample prior/train independently. Use fixed head slices for two unkeyed pairs."),
            ("Leave-one-out ablation", "Disable case/punctuation, dates, numeric/units or sentinels/nulls one at a time."),
            ("COMA parity", "Check candidate identity, order, scores and run results across 1,200 control keys."),
        ],
        "note": "Evidence: protocol.yaml, sampling_summary.csv and coma_parity_check.csv.",
        "speaker_notes": (
            "Paweł. Explain the caps, ladder order and matcher settings. A pair with multiple "
            "positives can contribute fractional recovery. The parity control verifies that "
            "the COMA-scored control behaves like COMA. It is separate from the rule ablations."
        ),
    },
    {
        "title": "What did the diagnostics cover?",
        "context": "APPENDIX · TRANSLATION & COVERAGE",
        "cards": [
            ("Label ranking", "71 queries against 71 English labels. Break ties in lexical order."),
            ("Column distractor", "At L0, the payment-type distractor scored .85 and the true category .91."),
            ("L4 recoding", "Four columns changed. Zero of 12 measurable matches newly fell below .5 overlap."),
            ("DistributionBased", "9 of 12 L0 attempts succeeded. Three Olist pairs hit solver errors."),
        ],
        "note": "The L4 and DistributionBased diagnostics use seed 42.",
        "speaker_notes": (
            "Laskowski and Górniak. Label retrieval and schema matching use different ground "
            "truth. At L4 only category recoding changed values. Of 18 positives, 12 were "
            "measurable and six had ambiguous source names. The solver failures were on Olist "
            "payments, items and customers. The corrected split has 53,018 target rows."
        ),
    },
    {
        "title": "How to reproduce the run",
        "context": "APPENDIX · EVIDENCE TRAIL",
        "cards": [
            ("Verify inputs", "Use the locked environment and verify the Olist and Instacart checksums."),
            ("Run the grid", "Smoke-test seed 42, then run all ten seeds and check keys and COMA parity."),
            ("Reconcile", "Compare the archived summaries and inspect per-seed results, rankings and manifests."),
        ],
        "callout": "9,600 run keys · 49,201 ranked predictions · 39 reconciliation checks",
        "note": "Runbook: docs/m6-status.md. Evidence: evaluation/m6/.",
        "speaker_notes": (
            "Ashley. Use a separate run directory. The clean rerun used the checked-in M5 archive "
            "because the submitted bundle has not been confirmed. Historical comparison uses "
            "the available summaries and manifests. The runbook regenerates raw outputs."
        ),
    },
]


def rgb(color: str) -> RGBColor:
    return RGBColor.from_string(color)


def text_box(slide, message, x, y, width, height, size, *, bold=False, color=INK):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(width), Inches(height))
    frame = shape.text_frame
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.text = message
    for paragraph in frame.paragraphs:
        paragraph.font.name = "Arial"
        paragraph.font.size = Pt(size)
        paragraph.font.bold = bold
        paragraph.font.color.rgb = rgb(color)


def panel(slide, x, y, width, height, color):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(width), Inches(height)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(color)
    shape.line.fill.background()


def card(slide, contents, x, y, width, height, color=WHITE):
    title, body = contents
    panel(slide, x, y, width, height, color)
    text_box(slide, title, x + .24, y + .24, width - .48, .33, 17, bold=True, color=TEAL)
    text_box(slide, body, x + .24, y + .72, width - .48, height - .92, 20)


def table_slide(slide, rows, width):
    shape = slide.shapes.add_table(
        len(rows), len(rows[0]), Inches(.72), Inches(1.70), Inches(width), Inches(.64 * len(rows))
    )
    table = shape.table
    table.first_row = table.horz_banding = False
    table.columns[0].width = Inches(width * .36)
    for column in list(table.columns)[1:]:
        column.width = Inches(width * .64 / (len(rows[0]) - 1))
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            cell = table.cell(i, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(TEAL if i == 0 else (WHITE if i % 2 else PALE))
            cell.margin_left = Inches(.16)
            cell.margin_top = Inches(.16)
            cell.text = value
            font = cell.text_frame.paragraphs[0].font
            font.name = "Arial"
            font.bold = i == 0 or j != 0
            font.size = Pt(16 if i == 0 else 21)
            font.color.rgb = rgb(WHITE if i == 0 else INK)


def powerpoint(path: Path, recovery_image: Path) -> None:
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    prs.core_properties.title = "Valentine on messy Kaggle tables"
    prs.core_properties.subject = "Milestone 6 defence"
    for entry in SLIDES:
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        cover = entry.get("cover", False)
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = rgb(INK if cover else PAPER)
        text_box(
            slide, entry["context"], .72, .51, 11.89, .30, 13,
            bold=True, color=LIGHT if cover else TEAL,
        )
        if cover:
            text_box(slide, entry["title"], .72, 1.65, 10.2, 1.8, 52, bold=True, color=WHITE)
            text_box(slide, entry["subtitle"], .75, 4.12, 9.8, 1.05, 29, color=LIGHT)
        else:
            text_box(slide, entry["title"], .72, .89, 11.89, .64, 34, bold=True)
        if "table" in entry:
            table_slide(slide, entry["table"], 7.65 if "side" in entry else 11.89)
        if "side" in entry:
            card(slide, entry["side"], 8.60, 1.70, 4.01, 2.56, PALE)
        if "cards" in entry:
            cards = entry["cards"]
            columns = 3 if len(cards) == 3 else 2
            width = (11.89 - .23 * (columns - 1)) / columns
            height = 2.05 if columns == 2 else 2.87
            top = 4.00 if "table" in entry else 1.70
            for index, content in enumerate(cards):
                row, column = divmod(index, columns)
                card(slide, content, .72 + column * (width + .23), top + row * (height + .23),
                     width, height)
        if "figure" in entry:
            panel(slide, .72, 1.57, 11.89, 5.13, WHITE)
            picture = slide.shapes.add_picture(
                str(recovery_image), Inches(.93), Inches(1.72), width=Inches(11.45)
            )
            max_height = Inches(4.80)
            if picture.height > max_height:
                picture.width = int(picture.width * max_height / picture.height)
                picture.height = max_height
            picture.left = (prs.slide_width - picture.width) // 2
        if "callout" in entry:
            top = 5.92
            panel(slide, .72, top, 11.89, .62, PALE)
            text_box(slide, entry["callout"], .94, top + .17, 11.40, .40, 17, bold=True)
        text_box(slide, entry["note"], .72, 7.03, 11.89, .30, 12,
                 color=LIGHT if cover else MUTED)
        slide.notes_slide.notes_text_frame.text = entry["speaker_notes"]
    prs.save(path)


PRINT_TEMPLATE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><title>Valentine on messy Kaggle tables</title>
<style>
@page { size: 13.333in 7.5in; margin: 0 }
* { box-sizing: border-box }
body { margin: 0; font: 20pt Arial, sans-serif; color: #152d2c }
section { height: 7.5in; position: relative; padding: .51in .72in; background: #f6f8f5;
          break-after: page; print-color-adjust: exact }
section:last-child { break-after: auto }
section.cover { background: #152d2c; color: white }
.context { color: #086e62; font-size: 13pt; font-weight: bold; margin: 0 0 .11in }
.cover .context, .cover .note, .subtitle { color: #bde6d7 }
h1 { margin: 0; font-size: 34pt }
.cover h1 { margin-top: .9in; font-size: 52pt; max-width: 10.2in }
.subtitle { position: absolute; top: 4.12in; max-width: 9.8in; margin: 0; font-size: 29pt }
.figure { position: absolute; top: 1.57in; left: .72in; width: 11.89in; height: 5.13in;
          padding: .15in .22in; background: white; display: flex; justify-content: center;
          align-items: flex-start }
img { max-width: 100%; max-height: 100%; object-fit: contain }
.cards { position: absolute; left: .72in; right: .72in; top: 1.70in; display: grid;
         grid-template-columns: repeat(2, 1fr); gap: .23in }
.cards.three { grid-template-columns: repeat(3, 1fr) }
.with-table .cards { top: 4in }
.card { background: white; padding: .24in; height: 2.05in }
.three .card { height: 2.87in }
.card h2 { font-size: 17pt; color: #086e62; margin: 0 0 .2in }
.card p { margin: 0; white-space: pre-line }
.side { position: absolute; top: 1.70in; left: 8.60in; width: 4.01in; height: 2.56in;
        background: #e2f0ea }
table { position: absolute; left: .72in; top: 1.70in; width: 11.89in;
        border-collapse: collapse; table-layout: fixed; font-size: 21pt }
.with-side table { width: 7.65in }
td, th { text-align: left; height: .64in; padding: .1in .16in; background: white }
td:not(:first-child) { font-weight: bold }
tbody tr:nth-child(even) td { background: #e2f0ea }
th { color: white; background: #086e62; font-size: 16pt }
th:first-child { width: 36% }
.callout { position: absolute; left: .72in; right: .72in; top: 5.92in; height: .62in;
           margin: 0; padding: .17in .22in; background: #e2f0ea; font-size: 17pt; font-weight: bold }
.note { position: absolute; bottom: .28in; margin: 0; font-size: 12pt; color: #445d59 }
</style>
"""


def html_card(title, body, extra_class=""):
    return (
        f'<article class="card {extra_class}">'
        f"<h2>{escape(title)}</h2><p>{escape(body)}</p></article>"
    )


def print_source(path: Path, figures: Path) -> None:
    pages = []
    for slide in SLIDES:
        classes = ["cover"] if slide.get("cover") else []
        classes.extend(f"with-{key}" for key in ("table", "side") if key in slide)
        parts = [
            '<section class="' + " ".join(classes) + '">',
            f'<p class="context">{escape(slide["context"])}</p>',
            f'<h1>{escape(slide["title"])}</h1>',
        ]
        if "subtitle" in slide:
            parts.append(f'<p class="subtitle">{escape(slide["subtitle"])}</p>')
        if "figure" in slide:
            src = (figures / f'm5_{slide["figure"]}.svg').resolve().as_uri()
            parts.append(f'<div class="figure"><img src="{src}" alt="{escape(slide["title"])}"></div>')
        if "table" in slide:
            header, *rows = slide["table"]
            cells = "".join(f"<th>{escape(value)}</th>" for value in header)
            parts.append(f"<table><thead><tr>{cells}</tr></thead><tbody>")
            for row in rows:
                cells = "".join(f"<td>{escape(value)}</td>" for value in row)
                parts.append(f"<tr>{cells}</tr>")
            parts.append("</tbody></table>")
        if "side" in slide:
            parts.append(html_card(*slide["side"], extra_class="side"))
        if "cards" in slide:
            classes = "cards three" if len(slide["cards"]) == 3 else "cards"
            parts.append(f'<div class="{classes}">')
            parts.extend(html_card(title, body) for title, body in slide["cards"])
            parts.append("</div>")
        if "callout" in slide:
            parts.append(f'<p class="callout">{escape(slide["callout"])}</p>')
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
    with TemporaryDirectory() as tmp:
        recovery_image = recovery_figure(runs, Path(tmp) / "recovery.png")
        powerpoint(args.out / "deck.pptx", recovery_image)
    print_source(args.print_source, figures)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
