"""Measure what L4 actually changes.

    python -m swsn.l4audit

L4 is the negative control: semantic substitution (synonyms, translation, opaque category
recoding) that the extension cannot repair. A negative control only means something if it
is shown to have changed the input, so this module records, per table column:

* the changed-cell fraction and distinct-value counts at cumulative L3 and L4,
* the *additional* change L4 makes on top of L3,
* the same change for each L4 operator applied alone, so an operator that silently
  touches nothing cannot be cited as the cause of a drop,
* and, per documented correspondence, whether its source column survived the renames and
  how its raw value overlap with the clean target changes between L3 and L4.

Columns are followed through ``Corrupted.rename_map`` because L1 renames them. A header
that L1 duplicated is marked ambiguous rather than guessed at.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from .benchmark import _oriented_pairs
from .corrupt import Corrupted, apply_level, load_ladder
from .probe import load_protocol
from .registry import load_registry
from .sampling import sample_by_key, sample_pair
from .schema_doc import SCHEMA_DIR, documented_correspondences, load_schema
from .tables import load_table

OUT = Path("evaluation/m5")
LEVEL = "L4"


def _values(series: pd.Series) -> list[str]:
    return ["" if pd.isna(value) else str(value) for value in series]


def _column_change(before: pd.Series, after: pd.Series) -> dict:
    left, right = _values(before), _values(after)
    n = max(len(left), len(right))
    changed = sum(a != b for a, b in zip(left, right)) + abs(len(left) - len(right))
    left_set, right_set = set(left), set(right)
    return {
        "n_cells": n,
        "changed_cells": changed,
        "fraction_changed": changed / n if n else 0.0,
        "distinct_before": len(left_set),
        "distinct_after": len(right_set),
        "new_distinct": len(right_set - left_set),
    }


def _follow(corrupted: Corrupted, original: str) -> tuple[pd.Series | None, str]:
    """Find an original column in a corrupted frame, through the rename map."""
    final = corrupted.remap_column(original)
    columns = list(corrupted.df.columns)
    hits = [c for c in columns if c == final]
    if not hits:
        return None, "missing"
    if len(hits) > 1:
        return None, "ambiguous_header"
    return corrupted.df[final], ""


def _operator_ladders(ladder: dict) -> dict[str, dict]:
    """One single-operator ladder per L4 operator, reusing the declared params."""
    out = {}
    for raw in (ladder.get("levels") or {}).get(LEVEL, {}).get("operators") or []:
        out[raw["id"]] = {
            "levels": {
                "op": {
                    "description": f"{LEVEL} operator {raw['id']} applied alone",
                    "dimension": "D5",
                    "operators": [raw],
                }
            }
        }
    return out


def audit_frame(df: pd.DataFrame, seed: int, ladder: dict) -> list[dict]:
    """Change rows for one sampled source frame: L3, L4, L4-vs-L3, and each operator."""
    l3 = apply_level(df, "L3", ladder=ladder, seed=seed, cumulative=True)
    l4 = apply_level(df, LEVEL, ladder=ladder, seed=seed, cumulative=True)
    rows: list[dict] = []
    for column in df.columns:
        before = df[column]
        l3_col, l3_note = _follow(l3, column)
        l4_col, l4_note = _follow(l4, column)
        if l3_col is not None:
            rows.append({"scope": "L3_cumulative", "column": column, "note": "",
                         **_column_change(before, l3_col)})
        if l4_col is not None:
            rows.append({"scope": "L4_cumulative", "column": column, "note": "",
                         **_column_change(before, l4_col)})
        if l3_col is not None and l4_col is not None:
            rows.append({"scope": "L4_additional", "column": column, "note": "",
                         **_column_change(l3_col, l4_col)})
        for note in {l3_note, l4_note} - {""}:
            rows.append({"scope": "L4_cumulative", "column": column, "note": note,
                         **_column_change(before, before)})

    for operator_id, mini in _operator_ladders(ladder).items():
        applied = apply_level(df, "op", ladder=mini, seed=seed)
        for column in df.columns:
            after, note = _follow(applied, column)
            if after is None:
                rows.append({"scope": f"operator:{operator_id}", "column": column,
                             "note": note, **_column_change(df[column], df[column])})
                continue
            rows.append({"scope": f"operator:{operator_id}", "column": column,
                         "note": "", **_column_change(df[column], after)})
    return rows


def _overlap(left: pd.Series, right: pd.Series) -> float:
    a = {value for value in _values(left) if value}
    b = {value for value in _values(right) if value}
    return len(a & b) / len(a | b) if a | b else 0.0


def correspondence_rows(
    corrupted_l3: Corrupted,
    corrupted_l4: Corrupted,
    gt: list[tuple[str, str, str]],
    clean_b: pd.DataFrame,
    threshold: float,
) -> list[dict]:
    rows = []
    for col_a, col_b, stratum in gt:
        a_l3, _ = _follow(corrupted_l3, col_a)
        a_l4, note = _follow(corrupted_l4, col_a)
        b = clean_b[col_b] if col_b in clean_b.columns else None
        overlap_l3 = _overlap(a_l3, b) if a_l3 is not None and b is not None else None
        overlap_l4 = _overlap(a_l4, b) if a_l4 is not None and b is not None else None
        measurable = overlap_l3 is not None and overlap_l4 is not None
        below_l3 = measurable and overlap_l3 < threshold
        below_l4 = measurable and overlap_l4 < threshold
        rows.append({
            "col_a": col_a,
            "col_b": col_b,
            "stratum": stratum,
            "present_after_l4": a_l4 is not None,
            "note": note,
            "value_overlap_l3": overlap_l3,
            "value_overlap_l4": overlap_l4,
            # The three states the report needs: crossed below at L4, already below at
            # L3 (L4 did not cause it), and not measurable at all.
            "below_threshold_l3": below_l3 if measurable else None,
            "below_threshold_l4": below_l4 if measurable else None,
            "newly_below_at_l4": measurable and not below_l3 and below_l4,
            "already_below_at_l3": measurable and below_l3 and below_l4,
            "unmeasurable": not measurable,
            "destroyed_at_l4": below_l4,
        })
    return rows


def _summary(correspondences: pd.DataFrame) -> dict:
    """Counts behind the L4 claim, overall and per stratum."""
    def counts(cell: pd.DataFrame) -> dict:
        return {
            "n": len(cell),
            "measurable": int((~cell["unmeasurable"]).sum()),
            "below_threshold_l3": int(cell["below_threshold_l3"].fillna(False).sum()),
            "below_threshold_l4": int(cell["below_threshold_l4"].fillna(False).sum()),
            "newly_below_at_l4": int(cell["newly_below_at_l4"].sum()),
            "already_below_at_l3": int(cell["already_below_at_l3"].sum()),
            "unmeasurable": int(cell["unmeasurable"].sum()),
            "missing_after_l4": int((~cell["present_after_l4"]).sum()),
        }

    return {
        "overall": counts(correspondences),
        "by_stratum": {
            stratum: counts(cell)
            for stratum, cell in correspondences.groupby("stratum")
        },
    }


def run(
    protocol_path: Path = Path("evaluation/m5/protocol.yaml"),
    registry_path: Path = Path("data/datasets.yaml"),
    schema_dir: Path = SCHEMA_DIR,
    seed: int = 42,
    out: Path = OUT,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    protocol = load_protocol(protocol_path)
    registry = load_registry(registry_path)
    ladder = load_ladder()
    threshold = float((ladder.get("integrity") or {}).get("canonicalised_overlap_threshold", 0.5))
    sampling = protocol.get("sampling") or {}
    max_rows = int(sampling.get("max_rows_per_table", 5000))
    wanted = set(protocol.get("pairs") or [])

    changes, correspondences = [], []
    for pair in registry.pairs:
        if wanted and pair.id not in wanted:
            continue
        schema_path = schema_dir / f"{pair.a.dataset}.yaml"
        if not schema_path.exists():
            continue
        schema = load_schema(schema_path)
        tables = {
            pair.a.table: load_table(pair.a.dataset, pair.a.table),
            pair.b.table: load_table(pair.b.dataset, pair.b.table),
        }
        df_a, df_b = tables[pair.a.table], tables[pair.b.table]
        if pair.join_key and pair.pair_type.value == "p_split":
            df_a = sample_by_key(df_a, pair.join_key[0], max_rows=max_rows, seed=seed)
            df_b = sample_by_key(df_b, pair.join_key[1], max_rows=max_rows, seed=seed)
        elif pair.join_key:
            df_a, df_b = sample_pair(
                df_a, df_b, pair.join_key[0], pair.join_key[1], max_rows=max_rows, seed=seed
            )
        else:
            df_a = df_a.head(max_rows).reset_index(drop=True)
            df_b = df_b.head(max_rows).reset_index(drop=True)
        print(f"[audit] {pair.id}: {len(df_a)} x {len(df_b)} rows, "
              f"{len(df_a.columns)} source columns")

        for row in audit_frame(df_a, seed, ladder):
            changes.append({"pair_id": pair.id, **row})
        l3 = apply_level(df_a, "L3", ladder=ladder, seed=seed, cumulative=True)
        l4 = apply_level(df_a, LEVEL, ladder=ladder, seed=seed, cumulative=True)
        gt = _oriented_pairs(documented_correspondences(schema), pair.a.table, pair.b.table)
        for row in correspondence_rows(l3, l4, gt, df_b, threshold):
            correspondences.append({"pair_id": pair.id, **row})

    frames = (pd.DataFrame(changes), pd.DataFrame(correspondences))
    out.mkdir(parents=True, exist_ok=True)
    frames[0].to_csv(out / "l4_changes.csv", index=False)
    frames[1].to_csv(out / "l4_correspondences.csv", index=False)
    summary = _summary(frames[1])
    summary["seed"] = seed
    summary["threshold"] = threshold
    (out / "l4_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    overall = summary["overall"]
    print(f"[out ] {out / 'l4_changes.csv'}  ({len(frames[0])} rows)")
    print(f"[out ] {out / 'l4_correspondences.csv'}  "
          f"({overall['n']} rows: {overall['newly_below_at_l4']} newly below at L4, "
          f"{overall['already_below_at_l3']} already below at L3, "
          f"{overall['unmeasurable']} unmeasurable)")
    return frames


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, default=Path("evaluation/m5/protocol.yaml"))
    parser.add_argument("--registry", type=Path, default=Path("data/datasets.yaml"))
    parser.add_argument("--schema-dir", type=Path, default=SCHEMA_DIR)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    run(args.protocol, args.registry, args.schema_dir, args.seed, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
