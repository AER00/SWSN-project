"""Reconcile a fresh protocol-v3 run with the tracked M5 evidence."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from .m5 import KEYS, OUT, PROTOCOL, load_predictions, load_protocol, load_runs, paired_differences
from .registry import load_registry
from .sampling import DEFAULT_MAX_ROWS, sample_by_key
from .tables import load_table

GRID_TABLES = (
    "grid_check", "coma_parity_check", "summary_by_matcher", "paired_differences",
    "strata", "secondary_metrics", "one_to_one_metrics", "sampling_summary",
    "denominators", "headline_evidence",
)
MANIFEST_FIELDS = ("seed", "modes", "protocol_version", "outputs", "inputs_sha256",
                   "packages", "datasets")


def compare_csv(name: str, left: pd.DataFrame, right: pd.DataFrame,
                tolerance: float = 1e-12) -> dict:
    try:
        pd.testing.assert_frame_equal(left, right, check_exact=False, atol=tolerance, rtol=0)
    except AssertionError as error:
        return {"check": name, "pass": False, "detail": str(error)}
    return {"check": name, "pass": True, "rows": len(right)}


def compare(reference: Path, rerun: Path) -> list[dict]:
    checks = []

    for name in GRID_TABLES:
        left = pd.read_csv(reference / f"{name}.csv")
        right = pd.read_csv(rerun / f"{name}.csv")
        checks.append(compare_csv(name, left, right))

    for seed in load_protocol(PROTOCOL)["seeds"]:
        path = Path("runs") / f"seed={seed}" / "manifest.json"
        old = json.loads((reference / path).read_text())
        new = json.loads((rerun / path).read_text())
        different = [field for field in MANIFEST_FIELDS if old[field] != new[field]]
        checks.append({"check": path.parent.name, "pass": not different,
                       "different_manifest_fields": different})
    return checks


def compare_diagnostics(reference: Path, rerun: Path) -> list[dict]:
    checks = []
    for path in sorted((reference / "diagnostics").glob("*.csv")):
        left = pd.read_csv(path)
        right = pd.read_csv(rerun / "diagnostics" / path.name)
        name = path.name
        if path.name == "distribution_based.csv":
            # The solver diagnostic includes local executable paths and elapsed time.
            left = left.drop(columns="runtime_s")
            right = right.drop(columns="runtime_s")
            for frame in (left, right):
                frame["error"] = frame["error"].str.split("/", n=1).str[0].str.strip()
            stable_pair = left["pair_id"].ne("instacart_prior__train")
            checks.append(compare_csv(
                "distribution_based.csv (coverage and outcomes)", left[["pair_id", "status"]],
                right[["pair_id", "status"]],
            ))
            left = left.loc[stable_pair]
            right = right.loc[right["pair_id"].ne("instacart_prior__train")]
            name += " (excluding corrected split)"
        tolerance = 1e-6 if "multilingual_e5" in path.name or "semantic_case" in path.name \
            else 1e-12
        checks.append(compare_csv(name, left, right, tolerance))
    for method in ("exact_normalised_equality", "rapidfuzz_fuzz_ratio", "multilingual_e5"):
        stem = rerun / "diagnostics" / f"translation_{method}"
        aligned = pd.read_csv(stem.with_suffix(".csv"))
        permuted = pd.read_csv(stem.with_name(f"{stem.name}_order_invariant42.csv"))
        sort = {"by": "query", "ignore_index": True}
        checks.append(compare_csv(
            f"{method} order invariance", aligned.sort_values(**sort),
            permuted.sort_values(**sort), 1e-6 if method == "multilingual_e5" else 0,
        ))
    return checks


def dataset_l2(runs: pd.DataFrame) -> pd.DataFrame:
    rows = runs.loc[
        runs["mode"].eq("cumulative") & runs["level"].eq("L2") &
        runs["status"].eq("ok") & ~runs["recovery_at_1_degenerate"]
    ].copy()
    rows["hits"] = (rows["n_gt"] * rows["recovery_at_1"]).round().astype(int)
    by_seed = rows.groupby(["dataset", "matcher", "seed"], as_index=False).agg(
        pairs=("pair_id", "size"), correspondences=("n_gt", "sum"),
        hits=("hits", "sum"), pair_weighted=("recovery_at_1", "mean"),
    )
    by_seed["correspondence_weighted"] = by_seed["hits"] / by_seed["correspondences"]
    return by_seed


def header_sensitivity(runs: pd.DataFrame) -> pd.DataFrame:
    """Compare cumulative L2 on common successful cells, with and without ambiguous positives."""
    treatment = "normalised_coma"
    controls = ("coma", "jaccard", "normalised_coma_without_numbers_and_units")
    matchers = (treatment, *controls)
    rows = runs.loc[
        runs["mode"].eq("cumulative") & runs["level"].eq("L2") &
        runs["matcher"].isin(matchers) & runs["status"].eq("ok") &
        ~runs["recovery_at_1_degenerate"]
    ]
    cells = rows.groupby(["seed", "pair_id"])
    rows = rows.loc[cells["matcher"].transform("nunique").eq(len(matchers))]
    ambiguous = rows.groupby(["seed", "pair_id"])["n_gt_ambiguous"].transform("max").gt(0)
    comparisons = [(treatment, control) for control in controls]
    samples = {
        "all_eligible": rows,
        "no_ambiguous_positives": rows.loc[~ambiguous],
    }
    results = []
    for label, sample in samples.items():
        summary = paired_differences(sample, comparisons).reindex(
            columns=["control", "seeds", "mean", "correspondence_weighted_mean"]
        ).rename(columns={"mean": "pair_weighted_mean"})
        denominator = sample.loc[sample["matcher"].eq(treatment)]
        summary.insert(0, "sample", label)
        summary["pair_seed_cells"] = len(denominator)
        summary["correspondences"] = int(denominator["n_gt"].sum())
        results.append(summary)
    return pd.concat(results, ignore_index=True)


def split_inputs(pair_ids: list[str], seeds: list[int], max_keys: int) -> pd.DataFrame:
    pairs = load_registry(Path("data/datasets.yaml")).pairs
    rows = []
    for pair in pairs:
        if pair.id not in pair_ids or pair.pair_type.value != "p_split":
            continue
        a, b = [load_table(side.dataset, side.table) for side in (pair.a, pair.b)]
        key_a, key_b = pair.join_key
        for seed in seeds:
            sample_a = sample_by_key(a, key_a, max_keys, seed)
            sample_b = sample_by_key(b, key_b, max_keys, seed)
            overlap = len(set(sample_a[key_a]).intersection(sample_b[key_b]))
            rows.append({"pair_id": pair.id, "seed": seed, "rows_a": len(sample_a),
                         "rows_b": len(sample_b), "overlapping_keys": overlap})
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, default=OUT)
    parser.add_argument("--rerun", type=Path, required=True)
    args = parser.parse_args(argv)
    runs = load_runs(args.rerun)
    predictions = load_predictions(args.rerun)
    checks = compare(args.reference, args.rerun)
    checks.extend(compare_diagnostics(args.reference, args.rerun))
    per_run = runs.set_index(KEYS)
    per_prediction = predictions.groupby(KEYS).size()
    counts = per_run["n_predicted"].to_frame().join(per_prediction.rename("saved"), how="outer")
    prediction_ok = counts["n_predicted"].eq(counts["saved"].fillna(0)).all()
    checks.append({"check": "prediction counts by run key", "pass": bool(prediction_ok),
                   "rows": len(counts)})
    dataset_l2(runs).to_csv(args.rerun / "dataset_l2.csv", index=False)
    header_sensitivity(runs).to_csv(args.rerun / "header_sensitivity.csv", index=False)

    protocol = load_protocol(PROTOCOL)
    max_keys = int(protocol["sampling"].get("max_rows_per_table", DEFAULT_MAX_ROWS))
    split = split_inputs(protocol["pairs"], protocol["seeds"], max_keys)
    split.to_csv(args.rerun / "split_inputs.csv", index=False)
    split_ok = len(split) == len(protocol["seeds"]) and (
        split["rows_a"].gt(0) & split["rows_b"].gt(0) & split["overlapping_keys"].eq(0)
    ).all()
    checks.append({"check": "split input disjointness", "pass": bool(split_ok),
                   "rows": len(split)})
    results = {
        "runs": len(runs),
        "predictions": len(predictions),
        "failed": int(runs["status"].ne("ok").sum()),
        "recovery_at_1_ineligible": int(runs["recovery_at_1_degenerate"].sum()),
        "recovery_at_3_ineligible": int(runs["recovery_at_3_degenerate"].sum()),
        "runs_with_ambiguous_positives": int(runs["n_gt_ambiguous"].gt(0).sum()),
        "runs_with_ambiguous_traps": int(runs["n_traps_ambiguous"].gt(0).sum()),
        "trap_hits": int(runs["trap_hits"].sum()),
        "trap_count_across_runs": int(runs["n_traps"].sum()),
        "s3_correspondence_count_across_runs": int(runs["n_gt_S3"].sum()),
        "checks": checks,
    }
    output = args.rerun / "comparison.json"
    output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(output)
    return 0 if all(check["pass"] for check in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
