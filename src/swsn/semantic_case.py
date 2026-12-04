"""Column-level follow-up: can a semantic instance signal find the English category column?

    uv run --extra embedding python -m swsn.semantic_case

Gated in the protocol on the label-retrieval result (E5 beat both lexical baselines), this
runs the Olist `products` sample against the translation table twice: with plain
NormalisedComa and with `max(Jaccard, semantic)` on categorical columns.

Both documented targets are on the same source column: the Portuguese join key is S1, the
English category is S3. A source column can legitimately rank both, so the question is
whether the English column becomes reachable (Recovery@2 inclusion) without displacing
the Portuguese one from rank 1.

An unrelated text category column (Olist payment types) is added to the target table as a
distractor. If the embedding signal is real, it scores low against product categories; if
it scores high, the semantic score is matching "is a category" rather than meaning.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from .corrupt import apply_level
from .extension.semantic import E5_REVISION
from .probe import build_matcher, run_matcher
from .tables import load_table

OUT = Path("evaluation/m5")
PRODUCTS = "olist_products_dataset"
TRANSLATION = "product_category_name_translation"
SOURCE = "product_category_name"
TARGET_PT = "product_category_name"
TARGET_EN = "product_category_name_english"
DISTRACTOR = "category_distractor"
GT = {(SOURCE, TARGET_PT): "S1", (SOURCE, TARGET_EN): "S3"}
LEVELS = [("L0", "L0"), ("L2", "cumulative L2")]


def _frames(seed: int, max_rows: int = 5000) -> tuple[pd.DataFrame, pd.DataFrame]:
    products = load_table("olist", PRODUCTS).head(max_rows).reset_index(drop=True)
    translation = load_table("olist", TRANSLATION)
    payments = load_table("olist", "olist_order_payments_dataset")
    # A real category column from the same dataset, deliberately unrelated to product
    # categories: a semantic score that ranks it near the English category is noise.
    distractor = payments["payment_type"].dropna().astype(str).value_counts().index.tolist()
    targets = translation.copy()
    targets[DISTRACTOR] = [distractor[i % len(distractor)] for i in range(len(targets))]
    return products, targets


def _candidate_rows(matcher, matches, source_column: str, level_label: str) -> list[dict]:
    """All candidates for the source column, with components, filter status and rank."""
    details = getattr(matcher, "_candidate_details", {})
    rows = [
        (pair, scores) for pair, scores in details.items()
        if pair.source_column == source_column and pair.source_table == "products"
    ]
    rows.sort(key=lambda item: item[1]["score"], reverse=True)
    filtered = {pair for pair in matches if pair.source_table == "products"}
    out = []
    for rank, (pair, scores) in enumerate(rows, start=1):
        is_gt = (pair.source_column, pair.target_column) in GT
        name = "source"
        if pair.target_column == TARGET_PT:
            name = "portuguese_key"
        elif pair.target_column == TARGET_EN:
            name = "english_category"
        elif pair.target_column == DISTRACTOR:
            name = "distractor"
        out.append({
            "level": level_label,
            "matcher": type(matcher).__name__,
            "source_column": pair.source_column,
            "target_column": pair.target_column,
            "role": name,
            "stratum": GT.get((pair.source_column, pair.target_column)),
            "is_ground_truth": is_gt,
            "name_sim": scores.get("name_sim"),
            # The base matcher has no separate component keys; its value_sim *is* Jaccard.
            "jaccard": scores.get("jaccard", scores.get("value_sim")),
            "semantic": scores.get("semantic"),
            "value_sim": scores.get("value_sim"),
            "score": scores.get("score"),
            "in_filtered_output": pair in filtered,
            "rank": rank,
        })
    return out


def run(
    seed: int = 42,
    out: Path = OUT,
    revision: str = E5_REVISION,
    max_rows: int = 5000,
) -> pd.DataFrame:
    products, translation = _frames(seed, max_rows)
    all_rows = []
    summary = {"seed": seed, "revision": revision, "max_rows": max_rows, "levels": {}}
    for level, label in LEVELS:
        corrupted = apply_level(products, level, seed=seed, cumulative=(level != "L0"))
        source = corrupted.remap_column(SOURCE)
        for matcher_id, params in (
            ("normalised_coma", {"max_distinct_values": 1000, "seed": seed}),
            ("semantic_coma", {
                "max_distinct_values": 1000, "seed": seed,
                "categorical_max_distinct": 100, "revision": revision,
            }),
        ):
            matcher = build_matcher(matcher_id, params)
            # Source orientation: products -> translation, so a candidate's source_column
            # is the (possibly renamed) product column and target_column the label column.
            matches = run_matcher([corrupted.df, translation], matcher, ["products", "translation"])
            rows = _candidate_rows(matcher, matches, source, label)
            all_rows.extend(rows)
            targets = {row["role"]: row for row in rows if row["role"] != "source"}
            summary["levels"].setdefault(label, {})[matcher.__class__.__name__] = {
                "recovery_at_2": float(
                    sum(1 for row in rows
                        if row["target_column"] in {TARGET_PT, TARGET_EN}
                        and row["rank"] <= 2)
                    / len(GT)
                ),
                "portuguese_rank": targets.get("portuguese_key", {}).get("rank"),
                "english_rank": targets.get("english_category", {}).get("rank"),
                "english_in_filtered_output": targets.get("english_category", {}).get(
                    "in_filtered_output"
                ),
                "distractor_rank": targets.get("distractor", {}).get("rank"),
                "distractor_semantic": targets.get("distractor", {}).get("semantic"),
            }
            print(f"[case] {label:<13} {matcher.__class__.__name__:<14} "
                  f"PT rank {summary['levels'][label][matcher.__class__.__name__]['portuguese_rank']}"
                  f"  EN rank {summary['levels'][label][matcher.__class__.__name__]['english_rank']}"
                  f"  distractor rank "
                  f"{summary['levels'][label][matcher.__class__.__name__]['distractor_rank']}")
    frame = pd.DataFrame(all_rows)
    out.mkdir(parents=True, exist_ok=True)
    frame.to_csv(out / "semantic_case.csv", index=False)
    (out / "semantic_case_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[out ] {out / 'semantic_case.csv'}  ({len(frame)} candidate rows)")
    return frame


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--revision", default=E5_REVISION)
    parser.add_argument("--max-rows", type=int, default=5000)
    args = parser.parse_args(argv)
    run(args.seed, args.out, args.revision, args.max_rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
