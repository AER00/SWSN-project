"""Build the M5 vector figures from the repeated-seed results.

    uv run python -m swsn.m5_report

Two figures, both readable without the report:

* ``m5_recovery.svg`` — Recovery@1 by ladder level, mean across seeds with the observed
  seed range as a band, cumulative and attribution side by side.
* ``m5_ablation_pairs.svg`` — at cumulative L2, the mean effect of each ablation and the
  per-pair breakdown of the one that matters. This is the view M4 lacked: it shows which
  pair carries an ablation effect instead of only its average.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

# Protocol v3 results (corrected COMA-parity control); v2 evidence is in release_candidate/.
OUT = Path("evaluation/m5/v3")
FIGURES = Path("reports/figures")
LEVELS = ["L0", "L1", "L2", "L3", "L4"]
LEVEL_LABELS = ["L0\nOriginal", "L1\nHeaders", "L2\nFormats", "L3\nNoise", "L4\nMeaning"]
FULL = "normalised_coma"
INK = "#172b3a"
MUTED = "#435a69"
TEAL = "#006c66"
ORANGE = "#a64b14"
MATCHERS = (
    (FULL, "NormalisedComa", TEAL, "-", "o"),
    ("coma", "Valentine COMA", "#375e96", "--", "s"),
    ("jaccard", "Valentine Jaccard", ORANGE, ":", "^"),
)
ABLATIONS = (
    ("normalised_coma_without_case_and_punctuation", "Case/punctuation"),
    ("normalised_coma_without_dates", "Dates"),
    ("normalised_coma_without_numbers_and_units", "Numbers/units"),
    ("normalised_coma_without_sentinels_and_nulls", "Sentinels/nulls"),
)
# normalised_coma_no_cleanup is not a cleanup ablation under protocol v3: it is the
# COMA-parity control, so "full minus it" is the NormalisedComa-versus-COMA difference,
# which moves the scorer and selection as well as the cleanup. It is reported with the
# COMA comparison, not in this figure.


def _save(fig, out: Path, dpi: int = 200) -> None:
    """SVG for the report, PNG for the deck — same code path, same figure."""
    out.parent.mkdir(parents=True, exist_ok=True)
    kwargs = {"format": "svg"} if out.suffix == ".svg" else {"format": "png", "dpi": dpi}
    fig.savefig(out, bbox_inches="tight", facecolor="white", **kwargs)


def usable(runs: pd.DataFrame) -> pd.DataFrame:
    return runs.loc[runs["status"].eq("ok") & ~runs["recovery_at_1_degenerate"]]


def _style(ax, title: str) -> None:
    ax.set_title(title, color=INK, fontsize=13, loc="left", pad=12)
    ax.grid(axis="y", color="#d7e2df", linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#b7c6c2")
    ax.tick_params(colors=MUTED, labelsize=10)
    ax.set_xticks(range(len(LEVELS)), LEVEL_LABELS, fontsize=9)


def _seed_band(runs: pd.DataFrame, matcher: str) -> pd.DataFrame:
    per_seed = (
        runs[runs["matcher"].eq(matcher)]
        .groupby(["seed", "level"])["recovery_at_1"].mean()
        .unstack("level")[LEVELS]
    )
    return per_seed.agg(["mean", "min", "max"]).T


def recovery_figure(runs: pd.DataFrame, out: Path) -> Path:
    runs = usable(runs)
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.8), sharey=True)
    positions = list(range(len(LEVELS)))
    for ax, mode, title in zip(axes, ("cumulative", "attribution"),
                               ("Cumulative noise", "One level at a time")):
        for matcher, label, color, style, marker in MATCHERS:
            band = _seed_band(runs[runs["mode"].eq(mode)], matcher)
            ax.fill_between(positions, band["min"], band["max"], color=color, alpha=0.13,
                            linewidth=0)
            ax.plot(positions, band["mean"], style, label=label, color=color, marker=marker,
                    linewidth=2.6, markersize=7)
        _style(ax, title)
        ax.set_ylim(0, 1.02)
    axes[0].set_ylabel("Mean Recovery@1 across pairs", color=INK, fontsize=11)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(.5, .02), frameon=False,
               ncols=3, fontsize=11, labelcolor=INK)
    fig.text(.5, -0.02, "Line: mean of ten seeds. Band: observed seed minimum–maximum, "
             "variation under sampling and corruption only.", color=MUTED, fontsize=9,
             ha="center")
    fig.tight_layout(rect=(0, .10, 1, 1))
    _save(fig, out)
    plt.close(fig)
    return out


def _ablation_deltas(runs: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Seed-level deltas (full minus variant) at cumulative L2, per ablation and per pair."""
    cell = runs[runs["mode"].eq("cumulative") & runs["level"].eq("L2")]
    full = cell[cell["matcher"].eq(FULL)].set_index(["seed", "pair_id"])["recovery_at_1"]
    overall, per_pair = [], []
    for matcher, label in ABLATIONS:
        variant = cell[cell["matcher"].eq(matcher)].set_index(["seed", "pair_id"])["recovery_at_1"]
        delta = (full - variant).dropna()
        if delta.empty:
            continue
        overall.append({"ablation": label, "mean": delta.mean(), "min": delta.min(),
                        "max": delta.max()})
        grouped = delta.groupby("pair_id")
        for pair, values in grouped:
            if values.abs().max() > 0:
                per_pair.append({"ablation": label, "pair_id": pair,
                                 "mean": values.mean(), "min": values.min(),
                                 "max": values.max()})
    return pd.DataFrame(overall), pd.DataFrame(per_pair)


def _focus_deltas(runs: pd.DataFrame, matcher: str) -> pd.DataFrame:
    """Seed-level deltas for one ablation, per pair, keeping only pairs with any effect."""
    cell = runs[runs["mode"].eq("cumulative") & runs["level"].eq("L2")]
    full = cell[cell["matcher"].eq(FULL)].set_index(["seed", "pair_id"])["recovery_at_1"]
    variant = cell[cell["matcher"].eq(matcher)].set_index(["seed", "pair_id"])["recovery_at_1"]
    delta = (full - variant).dropna().reset_index()
    active = delta.groupby("pair_id")["recovery_at_1"].apply(lambda s: s.abs().max() > 0)
    return delta[delta["pair_id"].isin(active[active].index)]


def ablation_pairs_figure(runs: pd.DataFrame, out: Path) -> Path:
    runs = usable(runs)
    overall, _ = _ablation_deltas(runs)
    # The per-pair panel follows the number/units ablation: it is the only component with
    # an effect at cumulative L2, and the one M4 claimed produced the 8.3-point difference.
    focus = "normalised_coma_without_numbers_and_units"
    detail = _focus_deltas(runs, focus)

    fig, axes = plt.subplots(1, 2, figsize=(11.8, 4.8),
                             gridspec_kw={"width_ratios": [1, 1.2]})

    ax = axes[0]
    y = list(range(len(overall)))
    ax.barh(y, overall["mean"], color=TEAL, height=0.6)
    for position, (_, row) in zip(y, overall.iterrows()):
        ax.text(row["mean"] + 0.0015, position, f"{row['mean'] * 100:+.1f}pp",
                va="center", fontsize=9, color=MUTED)
    ax.set_yticks(y, overall["ablation"], fontsize=10)
    ax.invert_yaxis()
    ax.axvline(0, color="#b7c6c2", linewidth=0.8)
    _bar_style(ax, "Mean effect of each ablation", "Recovery@1 lost (percentage points)")
    ax.set_xlim(0, max(overall["mean"]) * 1.35)
    ax.set_xticks([0, .01, .02, .03, .04], ["0", "1", "2", "3", "4"])

    ax = axes[1]
    if detail.empty:
        ax.set_visible(False)
    else:
        pairs = sorted(detail["pair_id"].unique())
        for index, pair in enumerate(pairs):
            values = detail.loc[detail["pair_id"].eq(pair), "recovery_at_1"] * 100
            jitter = [(step % 5 - 2) * 0.035 for step in range(len(values))]
            ax.scatter(values, [index + offset for offset in jitter], s=42, color=TEAL,
                       alpha=0.55, edgecolor="white", linewidth=0.6, zorder=3)
            ax.plot([values.mean()] * 2, [index - 0.32, index + 0.32], color=INK,
                    linewidth=2.2, zorder=4)
        ax.set_yticks(range(len(pairs)), [pair.replace("__", "/") for pair in pairs],
                      fontsize=10)
        ax.set_ylim(-0.6, len(pairs) - 0.4)
        _bar_style(ax, "Which pairs carry it: numbers/units",
                   "Recovery@1 lost (percentage points)",
                   formatter=lambda value, _: f"{value:.0f}")
        # A pair-seed cell can be negative (the ablation recovers more); never clip it.
        lowest = float(detail["recovery_at_1"].min()) * 100
        ax.set_xlim(min(-5.0, lowest - 8.0), 105)
        if lowest < 0:
            ax.axvline(0, color="#b7c6c2", linewidth=0.8, zorder=1)
        ax.text(0.99, 0.94, "dots: one per seed · bar: mean",
                transform=ax.transAxes, ha="right", va="top", fontsize=9, color=MUTED)

    fig.tight_layout(rect=(0, .08, 1, .96))
    fig.text(.5, .01, "Cumulative L2, ten seeds. Difference is full NormalisedComa minus the "
             "ablation, over common pairs; a negative cell means the ablation recovered "
             "more. Most pair-seed cells are exactly 0, so the mean is small even where "
             "the effect is a full 1.0.",
             color=MUTED, fontsize=9, ha="center")
    _save(fig, out)
    plt.close(fig)
    return out


def _bar_style(ax, title: str, xlabel: str, formatter=None) -> None:
    ax.set_title(title, color=INK, fontsize=13, loc="left", pad=12)
    ax.grid(axis="x", color="#d7e2df", linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#b7c6c2")
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.set_xlabel(xlabel, color=MUTED, fontsize=9)
    ax.xaxis.set_major_formatter(
        formatter or (lambda value, _: f"{value * 100:+.0f}")
    )
    ax.margins(x=0.18)


def build(out: Path = OUT, figures: Path = FIGURES) -> list[Path]:
    runs = pd.read_csv(out / "all_runs.csv")
    return [
        recovery_figure(runs, figures / "m5_recovery.svg"),
        ablation_pairs_figure(runs, figures / "m5_ablation_pairs.svg"),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--figures", type=Path, default=FIGURES)
    args = parser.parse_args(argv)
    for path in build(args.out, args.figures):
        print(f"[out ] {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
