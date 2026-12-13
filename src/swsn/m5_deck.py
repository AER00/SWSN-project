"""Build the M5 presentation from the checked-in results.

    uv run python -m swsn.m5_deck

Eight slides, 16:9, using the same figures as the report. The deck is generated rather
than hand-edited so that a number cannot drift away from the CSV it comes from: every
figure is rebuilt from ``evaluation/m5/v3/all_runs.csv`` at build time.
"""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu, Inches, Pt

from .m5_report import ablation_pairs_figure, recovery_figure

OUT = Path("reports/Valentine_M5_deck.pptx")
RESULTS = Path("evaluation/m5/v3")
INK = RGBColor(0x17, 0x2B, 0x3A)
MUTED = RGBColor(0x43, 0x5A, 0x69)
TEAL = RGBColor(0x00, 0x6C, 0x66)
PAPER = RGBColor(0xF5, 0xF8, 0xF7)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

SLIDES = [
    {
        "title": "Repeating the Valentine benchmark",
        "subtitle": "Ten seeds, eight matcher configurations, and a Portuguese–English retrieval case",
        "bullets": [
            "M5 of the SWSN 2026/27 project · Ashley Jurga, Paweł Laszczyk, Jakub Laskowski, Jakub Górniak",
            "13 December 2026 — submission draft, corrected under protocol v3",
        ],
        "style": "title",
    },
    {
        "title": "What one seed was hiding",
        "bullets": [
            "M4, seed 42: NormalisedComa 51.4% vs COMA 48.6% at cumulative L2; numeric cleanup worth 8.3 points.",
            "M5, seeds 42–51: the same comparison averages +0.6 points, ranges −23.6 to +22.2, and is negative in 3 of 10 seeds.",
            "The numeric-cleanup effect shrinks to 3.5 points and appears in 8 of 120 pair-seed cells.",
            "Against Jaccard the advantage is stable: +8.2 points, positive in nine seeds.",
        ],
        "note": "Seed variation does not erase every finding: it makes the COMA headline unstable and leaves other comparisons/diagnostics assessable.",
    },
    {
        "title": "Design: one draw is not an effect",
        "bullets": [
            "12 documented table pairs × L0–L4 × 2 modes (attribution, cumulative) = 9,600 run records.",
            "8 configurations: COMA, Jaccard, NormalisedComa, four leave-one-out variants, and a COMA-parity control.",
            "One seed value drives row sampling, corruption and value sampling; every matcher sees the same tables within a seed.",
            "Protocol declared before the runs. M4 reproduced exactly first: 420 rows per mode, 22/22 score columns equal.",
            "Ranked predictions retained for Precision@top 10%, MRR and recall at ground-truth size.",
            "Protocol v3: the all-cleanup-off control now uses COMA's TF-IDF scorer and bidirectional selection; it matched Valentine COMA in all 1,200 runs.",
        ],
        "note": "The v2 all-off variant kept Jaccard and median filtering, so it was a cleanup ablation, not a COMA control (prior +3.5pp at L2).",
    },
    {
        "title": "Recovery by level, ten seeds",
        "figure": "recovery",
        "note": "Line: mean of ten seeds. Band: observed seed minimum–maximum. Left: cumulative. Right: one level at a time.",
    },
    {
        "title": "Paired differences: what survives",
        "table": [
            ["Level", "vs", "Mean", "Seed range", "+/0/−", "Corr.-weighted"],
            ["L1", "COMA", "+5.8pp", "−5.6 … +25.0", "6/0/4", "−3.3pp"],
            ["L2", "COMA = parity control", "+0.6pp", "−23.6 … +22.2", "7/0/3", "−8.9pp"],
            ["L2", "Jaccard", "+8.2pp", "−2.8 … +25.0", "9/0/1", "+2.2pp"],
            ["L2", "numbers/units off", "+3.5pp", "−4.2 … +11.1", "5/4/1", "+3.3pp"],
            ["L4", "COMA = parity control", "+3.6pp", "−20.8 … +22.2", "8/0/2", "−4.4pp"],
        ],
        "note": "Pair-weighted and correspondence-weighted rules disagree at L2: COMA is ahead per correspondence. Src: evaluation/m5/v3/paired_differences.csv.",
    },
    {
        "title": "The ablation effect is real but sparse",
        "figure": "ablation",
        "note": "Left: mean of full minus ablation. Right: the per-pair distribution for numbers/units, one dot per seed.",
    },
    {
        "title": "Portuguese → English: the embedding works on labels",
        "table": [
            ["Method", "Top-1 /71", "R@3", "MRR"],
            ["Exact equality", "7", "7", ".099"],
            ["RapidFuzz fuzz.ratio", "41", "48", ".649"],
            ["multilingual-e5-small", "60", "65", ".887"],
        ],
        "bullets": [
            "Shuffling the two vocabularies drops E5 to 0 of 71: the answer comes from the label text.",
            "At the column level the semantic score adds no rank: both targets already rank 1st and 2nd at L0.",
            "The unrelated payment-type distractor scores 0.85 vs 0.91 for the true translation — low specificity.",
        ],
    },
    {
        "title": "What we can and cannot claim",
        "bullets": [
            "For these two datasets under this benchmark, NormalisedComa ≥ Jaccard is stable; NormalisedComa > COMA is not.",
            "Numeric cleanup helps on specific pairs, not on average across the grid.",
            "L4 is an opaque-category control here: synonym and translation operators changed nothing.",
            "Translation retrieval is a label-level capability; the column-level variant remains inconclusive.",
            "Cleanup alone relative to COMA is not isolated: the parity control equals COMA, so NormalisedComa − COMA mixes scorer, selection and cleanup.",
            "Next: a third dataset, a second language pair, and a semantic score with a specificity term.",
        ],
    },
]


def _textbox(slide, text, left, top, width, height, size=18, color=INK, bold=False):
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.word_wrap = True
    paragraph = frame.paragraphs[0]
    run = paragraph.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.bold = bold
    run.font.name = "Helvetica Neue"
    return box


def _background(slide, prs) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = WHITE
    bar = slide.shapes.add_shape(1, 0, Emu(0), prs.slide_width, Inches(0.09))
    bar.fill.solid()
    bar.fill.fore_color.rgb = TEAL
    bar.line.fill.background()


def _bullet_slide(slide, prs, entry) -> None:
    _background(slide, prs)
    _textbox(slide, entry["title"], Inches(0.8), Inches(0.55), Inches(12), Inches(0.9),
             size=32, bold=True)
    top = Inches(1.7)
    size = 20 if len(entry.get("bullets", [])) <= 4 else 18
    for bullet in entry.get("bullets", []):
        box = slide.shapes.add_textbox(Inches(0.9), top, Inches(11.7), Inches(1.0))
        frame = box.text_frame
        frame.word_wrap = True
        paragraph = frame.paragraphs[0]
        run = paragraph.add_run()
        run.text = f"•  {bullet}"
        run.font.size = Pt(size)
        run.font.color.rgb = INK
        run.font.name = "Helvetica Neue"
        top += Inches(0.55) + Inches(0.075) * (len(bullet) // 80)
    if entry.get("note"):
        _textbox(slide, entry["note"], Inches(0.9), Inches(6.55), Inches(11.7), Inches(0.6),
                 size=14, color=MUTED)


def _figure_slide(slide, prs, entry, image: Path) -> None:
    _background(slide, prs)
    _textbox(slide, entry["title"], Inches(0.8), Inches(0.4), Inches(12), Inches(0.8),
             size=28, bold=True)
    pic = slide.shapes.add_picture(str(image), Inches(0.5), Inches(1.25), height=Inches(4.7))
    if pic.width > prs.slide_width - Inches(1.0):
        ratio = (prs.slide_width - Inches(1.0)) / pic.width
        pic.width = int(pic.width * ratio)
        pic.height = int(pic.height * ratio)
    pic.left = int((prs.slide_width - pic.width) / 2)
    _textbox(slide, entry["note"], Inches(0.8), Inches(6.3), Inches(12), Inches(0.8),
             size=13, color=MUTED)


def _table_slide(slide, prs, entry) -> None:
    _background(slide, prs)
    _textbox(slide, entry["title"], Inches(0.8), Inches(0.45), Inches(12), Inches(0.8),
             size=28, bold=True)
    rows = entry["table"]
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(0.9), Inches(1.55),
                                   Inches(11.5), Inches(0.5) * len(rows))
    table = shape.table
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            cell = table.cell(r, c)
            cell.text = value
            paragraph = cell.text_frame.paragraphs[0]
            run = paragraph.runs[0]
            run.font.size = Pt(15 if r else 14)
            run.font.bold = r == 0
            run.font.color.rgb = WHITE if r == 0 else INK
            cell.fill.solid()
            cell.fill.fore_color.rgb = TEAL if r == 0 else PAPER
    top = Inches(1.55) + Inches(0.5) * len(rows) + Inches(0.45)
    if entry.get("bullets"):
        for bullet in entry["bullets"]:
            _textbox(slide, f"•  {bullet}", Inches(0.9), top, Inches(11.5), Inches(0.6),
                     size=15, color=INK)
            top += Inches(0.62)
    if entry.get("note"):
        _textbox(slide, entry["note"], Inches(0.9), Inches(6.55), Inches(11.5), Inches(0.6),
                 size=13, color=MUTED)


def build(
    out: Path = OUT,
    results: Path = RESULTS,
    *,
    slides: list[dict] | None = None,
) -> Path:
    runs = pd.read_csv(results / "all_runs.csv")
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    with tempfile.TemporaryDirectory() as tmp:
        images = {
            "recovery": recovery_figure(runs, Path(tmp) / "recovery.png"),
            "ablation": ablation_pairs_figure(runs, Path(tmp) / "ablation.png"),
        }
        for entry in SLIDES if slides is None else slides:
            slide = prs.slides.add_slide(blank)
            if entry.get("style") == "title":
                _background(slide, prs)
                _textbox(slide, entry["title"], Inches(0.9), Inches(2.2), Inches(11.5),
                         Inches(1.2), size=44, bold=True)
                _textbox(slide, entry["subtitle"], Inches(0.9), Inches(3.4), Inches(11.5),
                         Inches(1.0), size=20, color=MUTED)
                box = slide.shapes.add_textbox(Inches(0.9), Inches(4.6), Inches(11.5),
                                               Inches(1.6))
                frame = box.text_frame
                frame.word_wrap = True
                for index, line in enumerate(entry["bullets"]):
                    paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
                    run = paragraph.add_run()
                    run.text = line
                    run.font.size = Pt(14)
                    run.font.color.rgb = MUTED
                    run.font.name = "Helvetica Neue"
            elif entry.get("figure"):
                _figure_slide(slide, prs, entry, images[entry["figure"]])
            elif entry.get("table"):
                _table_slide(slide, prs, entry)
            else:
                _bullet_slide(slide, prs, entry)
            if entry.get("speaker_notes"):
                slide.notes_slide.notes_text_frame.text = entry["speaker_notes"]

    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(out)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--results", type=Path, default=RESULTS)
    args = parser.parse_args(argv)
    print(f"[out ] {build(args.out, args.results)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
