"""M5 repeated-seed benchmark: run the grid seed by seed, then summarize it honestly.

    python -m swsn.m5 grid
    python -m swsn.m5 grid --seeds 42 43          # partial coverage, explicitly reported
    python -m swsn.m5 summarize
    python -m swsn.m5 reproduce --reference evaluation/m4 --new "$DIR"

Why the grid is run per seed
----------------------------
One seed gives one number per cell. Ten seeds give a distribution over sampled and
corrupted tables, which is what a paired difference needs before it can be called a
difference. Each seed's output is committed to disk as soon as it finishes, so an
interrupted run resumes where it stopped instead of restarting the grid.

What the paired difference is, and is not
-----------------------------------------
For each seed, mode and level, the difference is computed only over pairs that succeeded
under both matchers in that same seed. The mean, the observed seed range and the count of
positive/zero/negative seeds are reported together. The range describes variation under
this benchmark's sampling and corruption on two fixed datasets — it is not a confidence
interval and the protocol forbids significance testing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from itertools import product
from pathlib import Path

import pandas as pd
from pandas.api.types import is_number

from .probe import load_protocol
from .run_benchmark import _extension_matchers, run

PROTOCOL = Path("evaluation/m5/protocol.yaml")
# Protocol v3 writes its grid here; v2 release-candidate evidence stays in release_candidate/.
OUT = Path("evaluation/m5/v3")
KEYS = ["seed", "pair_id", "level", "matcher", "mode"]
SCORE_COLUMNS = [
    "n_gt", "recovery_at_1", "recovery_at_3", "precision", "recall", "f1",
    "trap_hits", "n_predicted", "n_target_columns", "status", "error",
]


# --------------------------------------------------------------------------- grid


def _seed_dir(out: Path, seed: int) -> Path:
    return out / "runs" / f"seed={seed}"


def _complete(out: Path, seed: int) -> bool:
    directory = _seed_dir(out, seed)
    return all(
        (directory / f"results_{mode}.csv").exists()
        and (directory / f"predictions_{mode}.csv").exists()
        for mode in ("attribution", "cumulative")
    )


def run_grid(
    protocol_path: Path = PROTOCOL,
    out: Path = OUT,
    seeds: list[int] | None = None,
    force: bool = False,
) -> list[int]:
    """Run every declared seed in order, skipping seeds already on disk."""
    protocol = load_protocol(protocol_path)
    seeds = seeds or [int(seed) for seed in protocol["seeds"]]
    pairs = list(protocol.get("pairs") or []) or None
    done: list[int] = []
    for seed in sorted(seeds):
        if not force and _complete(out, seed):
            print(f"[skip] seed {seed}: results already on disk")
            done.append(seed)
            continue
        print(f"[grid] seed {seed}")
        run(
            protocol_path=protocol_path,
            pairs=pairs,
            out_dir=_seed_dir(out, seed),
            extension=True,
            seed=seed,
            save_predictions=True,
        )
        done.append(seed)
    return done


def load_runs(out: Path = OUT) -> pd.DataFrame:
    frames = []
    for path in sorted((out / "runs").glob("seed=*/results_*.csv")):
        frames.append(pd.read_csv(path))
    if not frames:
        raise FileNotFoundError(f"no results under {out / 'runs'}; run `python -m swsn.m5 grid`")
    return pd.concat(frames, ignore_index=True).sort_values(KEYS).reset_index(drop=True)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_grid(out: Path = OUT, protocol_path: Path = PROTOCOL) -> pd.DataFrame:
    """Check that the grid is complete, unique and run under one protocol hash.

    The denominator in every summary is the number of run keys that made it to disk. If a
    seed died halfway, or a pair was skipped, the summaries would average over a smaller
    grid without saying so. This writes ``grid_check.csv`` and returns it; ``summarize``
    refuses to continue when any check fails.
    """
    protocol = load_protocol(protocol_path)
    runs = load_runs(out)
    pairs = list(protocol["pairs"])
    levels = list(protocol["sets"]["c_syn"]["levels"])
    modes = list(protocol["modes"])
    matchers = [entry["id"] for entry in _extension_matchers(protocol)]
    expected = set(product(
        [int(seed) for seed in protocol["seeds"]], pairs, levels, matchers, modes
    ))
    actual_keys = list(zip(
        runs["seed"].astype(int), runs["pair_id"], runs["level"],
        runs["matcher"], runs["mode"], strict=True,
    ))
    actual = set(actual_keys)
    # Duplicates are counted on the key columns only, before set conversion.
    duplicate_rows = int(pd.DataFrame(actual_keys).duplicated().sum())

    current_hash = _sha256(protocol_path)
    rows = []
    for seed in sorted({int(seed) for seed in protocol["seeds"]}):
        directory = _seed_dir(out, seed)
        manifest_path = directory / "manifest.json"
        manifest_hash = None
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_hash = (manifest.get("inputs_sha256") or {}).get("protocol")
        seed_expected = expected & {
            key for key in expected if key[0] == seed
        }
        seed_actual = {key for key in actual if key[0] == seed}
        rows.append({
            "seed": seed,
            "expected_runs": len(seed_expected),
            "actual_runs": len(seed_actual),
            "missing": len(seed_expected - seed_actual),
            "extra": len(seed_actual - seed_expected),
            "protocol_sha256": manifest_hash,
            "protocol_matches_current": manifest_hash == current_hash,
        })
    total = {
        "seed": "all",
        "expected_runs": len(expected),
        "actual_runs": len(actual),
        "missing": len(expected - actual),
        "extra": len(actual - expected),
        "duplicate_keys": duplicate_rows,
        "protocol_hashes": len({
            row["protocol_sha256"] for row in rows if row["protocol_sha256"]
        }),
        "protocol_matches_current": all(row["protocol_matches_current"] for row in rows),
    }
    check = pd.DataFrame(rows + [total])
    out.mkdir(parents=True, exist_ok=True)
    check.to_csv(out / "grid_check.csv", index=False)
    return check


def grid_is_valid(check: pd.DataFrame) -> bool:
    total = check[check["seed"].astype(str) == "all"].iloc[0]
    return (
        int(total["missing"]) == 0
        and int(total["extra"]) == 0
        and int(total["duplicate_keys"]) == 0
        and bool(total["protocol_matches_current"])
    )


def load_predictions(out: Path = OUT) -> pd.DataFrame:
    frames = []
    for path in sorted((out / "runs").glob("seed=*/predictions_*.csv")):
        frame = pd.read_csv(path)
        frame["seed"] = int(path.parent.name.removeprefix("seed="))
        frames.append(frame)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


# ----------------------------------------------------------------------- summarize


def _usable(frame: pd.DataFrame) -> pd.DataFrame:
    """Successful rows only; Recovery@1 needs at least two target columns to say anything."""
    ok = frame[frame["status"] == "ok"]
    return ok[~ok["recovery_at_1_degenerate"]]


def paired_differences(
    runs: pd.DataFrame, comparisons: list[tuple[str, str]]
) -> pd.DataFrame:
    """Seed-level paired differences, pair- and correspondence-weighted.

    A pair enters a comparison for a seed only when both matchers produced a successful,
    non-degenerate row there — the common-pair rule the protocol declares.
    """
    runs = _usable(runs)
    runs = runs[runs["matcher"].isin({m for pair in comparisons for m in pair})]
    base = runs.set_index(["seed", "mode", "level", "pair_id"]).sort_index()
    rows = []
    for mode in sorted(runs["mode"].unique()):
        for level in sorted(runs["level"].unique()):
            for treatment, control in comparisons:
                for seed in sorted(runs["seed"].unique()):
                    cell = base.loc[(seed, mode, level)]
                    left = cell[cell["matcher"] == treatment]
                    right = cell[cell["matcher"] == control]
                    common = sorted(set(left.index) & set(right.index))
                    if not common:
                        continue
                    lft = left.loc[common]
                    rgt = right.loc[common]
                    diff = lft["recovery_at_1"] - rgt["recovery_at_1"]
                    n_gt = lft["n_gt"].astype(float)
                    pair_weighted = float(diff.mean())
                    without_aisles = diff[diff.index != "instacart_products__aisles"]
                    rows.append({
                        "mode": mode,
                        "level": level,
                        "treatment": treatment,
                        "control": control,
                        "seed": seed,
                        "n_pairs": len(common),
                        "n_correspondences": int(n_gt.sum()),
                        "n_ambiguous_correspondences": int(
                            lft["n_gt_ambiguous"].fillna(0).sum()
                            if "n_gt_ambiguous" in lft else 0
                        ),
                        "pair_weighted": pair_weighted,
                        "n_hits_treatment": float((lft["recovery_at_1"] * n_gt).sum()),
                        "n_hits_control": float((rgt["recovery_at_1"] * n_gt).sum()),
                        "correspondence_weighted": (
                            float((lft["recovery_at_1"] * n_gt).sum() / n_gt.sum())
                            - float((rgt["recovery_at_1"] * n_gt).sum() / n_gt.sum())
                        ) if n_gt.sum() else 0.0,
                        "pair_weighted_without_aisles": (
                            float(without_aisles.mean()) if len(without_aisles) else None
                        ),
                    })
    per_seed = pd.DataFrame(rows)
    if per_seed.empty:
        return per_seed

    def seed_stats(series: pd.Series) -> dict:
        return {
            "seeds": int(series.notna().sum()),
            "mean": float(series.mean()),
            "min": float(series.min()),
            "max": float(series.max()),
            "n_positive": int((series > 1e-12).sum()),
            "n_zero": int((series.abs() <= 1e-12).sum()),
            "n_negative": int((series < -1e-12).sum()),
        }

    grouped = []
    for key, cell in per_seed.groupby(["mode", "level", "treatment", "control"], sort=False):
        mode, level, treatment, control = key
        row = {"mode": mode, "level": level, "treatment": treatment, "control": control}
        row.update(seed_stats(cell["pair_weighted"]))
        row["correspondence_weighted_mean"] = float(cell["correspondence_weighted"].mean())
        row["correspondence_weighted_min"] = float(cell["correspondence_weighted"].min())
        row["correspondence_weighted_max"] = float(cell["correspondence_weighted"].max())
        row["without_aisles_mean"] = (
            float(cell["pair_weighted_without_aisles"].mean())
            if cell["pair_weighted_without_aisles"].notna().any() else None
        )
        row["mean_pairs"] = float(cell["n_pairs"].mean())
        row["mean_correspondences"] = float(cell["n_correspondences"].mean())
        row["mean_ambiguous_correspondences"] = float(
            cell["n_ambiguous_correspondences"].mean()
        )
        grouped.append(row)
    return pd.DataFrame(grouped)


def summary_by_matcher(runs: pd.DataFrame) -> pd.DataFrame:
    """Recovery@1 by mode, level and matcher: seed mean and observed seed range."""
    usable = _usable(runs)
    per_seed = (
        usable.groupby(["mode", "level", "matcher", "seed"], as_index=False)
        .agg(recovery_at_1=("recovery_at_1", "mean"), pairs=("pair_id", "nunique"))
    )
    out = (
        per_seed.groupby(["mode", "level", "matcher"], as_index=False)
        .agg(
            seeds=("seed", "nunique"),
            pairs=("pairs", "max"),
            mean=("recovery_at_1", "mean"),
            min=("recovery_at_1", "min"),
            max=("recovery_at_1", "max"),
        )
    )
    return out.sort_values(["mode", "level", "mean"], ascending=[True, True, False])


def secondary_metrics(predictions: pd.DataFrame, runs: pd.DataFrame) -> pd.DataFrame:
    """Precision@top 10%, MRR and recall at ground-truth size, from the ranked output.

    The headline Recovery@k only asks about the top of each source column. These three ask
    about the whole scored list, which is why the ranked predictions are saved:
    ``precision_top_10`` over the run's highest-scoring ``ceil(0.1*n)`` pairs,
    ``recall_at_gt_size`` within the top ``n_gt`` pairs, and MRR over the documented
    correspondences, with a correspondence the matcher never proposed scoring 0.
    """
    keys = ["seed", "mode", "level", "matcher", "pair_id"]
    grouped = (
        {key: cell for key, cell in predictions.groupby(keys, sort=False)}
        if not predictions.empty else {}
    )
    rows = []
    # Iterate the runs, not the predictions: a matcher that returned nothing must score 0,
    # not drop out of the average and flatter its own denominator.
    for _, run_row in runs[runs["status"].eq("ok")].iterrows():
        key = tuple(run_row[column] for column in keys)
        n_gt = int(run_row["n_gt"])
        if n_gt <= 0:
            continue
        cell = grouped.get(key)
        if cell is None or cell.empty:
            rows.append({**dict(zip(keys, key, strict=True)), "n_scored": 0,
                         "precision_top_10": 0.0, "mrr": 0.0, "recall_at_gt_size": 0.0})
            continue
        ranked = cell.sort_values("score", ascending=False, kind="stable")
        n_scored = len(ranked)
        k = max(1, math.ceil(0.10 * n_scored))
        hits = ranked[ranked["is_ground_truth"]]
        first_rank = hits.drop_duplicates(["source_column", "target_column"])
        mrr = float((1.0 / first_rank["rank"]).sum() / n_gt)
        rows.append({
            "seed": key[0], "mode": key[1], "level": key[2], "matcher": key[3],
            "pair_id": key[4],
            "n_scored": n_scored,
            "precision_top_10": float(ranked.head(k)["is_ground_truth"].sum() / k),
            "mrr": mrr,
            "recall_at_gt_size": float(ranked.head(n_gt)["is_ground_truth"].sum() / n_gt),
        })
    per_run = pd.DataFrame(rows)
    return (
        per_run.groupby(["mode", "level", "matcher"], as_index=False)
        .agg(
            seeds=("seed", "nunique"),
            runs=("pair_id", "size"),
            precision_top_10=("precision_top_10", "mean"),
            mrr=("mrr", "mean"),
            recall_at_gt_size=("recall_at_gt_size", "mean"),
        )
        .sort_values(["mode", "level", "matcher"])
    )


def stratum_summary(runs: pd.DataFrame) -> pd.DataFrame:
    """Correspondence-weighted recovery per stratum, averaged over seeds.

    ``hits`` and ``n_gt`` are summed across pairs; a stratum with no annotated positives in
    an evaluated slice stays empty rather than being reported as zero.
    """
    usable = _usable(runs)
    strata = [
        stratum
        for stratum in ("S1", "S2", "S3")
        if f"n_gt_{stratum}" in usable.columns
        and f"recovery_at_1_{stratum}" in usable.columns
    ]
    rows = []
    for (mode, level, matcher), cell in usable.groupby(["mode", "level", "matcher"]):
        for stratum in strata:
            n_col, r_col = f"n_gt_{stratum}", f"recovery_at_1_{stratum}"
            n_gt = cell[n_col].astype(float)
            present = n_gt.notna()
            if not present.any() or float(n_gt[present].sum()) == 0:
                rows.append({"mode": mode, "level": level, "matcher": matcher,
                             "stratum": stratum, "available": False,
                             "n_gt": 0, "hits": None, "recovery": None})
                continue
            hits = cell.loc[present, r_col].astype(float) * n_gt[present]
            # Sum across pairs within a seed, then average across seeds; the recovery is
            # the ratio of the two totals, not a mean of per-pair ratios.
            per_seed = pd.DataFrame({"seed": cell.loc[present, "seed"],
                                     "n_gt": n_gt[present], "hits": hits})
            seed_totals = per_seed.groupby("seed")[["n_gt", "hits"]].sum()
            rows.append({
                "mode": mode, "level": level, "matcher": matcher, "stratum": stratum,
                "available": True,
                "n_gt": float(seed_totals["n_gt"].mean()),
                "hits": float(seed_totals["hits"].mean()),
                "seeds": int(seed_totals.shape[0]),
                "recovery": float(seed_totals["hits"].sum() / seed_totals["n_gt"].sum()),
            })
    return pd.DataFrame(rows)


def sampling_summary(runs: pd.DataFrame) -> pd.DataFrame:
    """Actual sampled row counts per pair, so the join-key cap is auditable.

    The cap is on distinct join-key values, not rows: 5,000 order ids expand to as many
    item rows as those orders contain. Reporting only the cap would hide that.
    """
    grouped = runs.groupby("pair_id", as_index=False).agg(
        seeds=("seed", "nunique"),
        sampling=("sampling", lambda s: "/".join(sorted(set(s.dropna())))),
        n_rows_a_min=("n_rows_a", "min"),
        n_rows_a_max=("n_rows_a", "max"),
        n_rows_b_min=("n_rows_b", "min"),
        n_rows_b_max=("n_rows_b", "max"),
        n_target_columns=("n_target_columns", "max"),
        n_gt=("n_gt", "max"),
        n_traps=("n_traps", "max"),
    )
    return grouped.sort_values("pair_id")


def denominators(runs: pd.DataFrame) -> pd.DataFrame:
    """How many runs, pairs, correspondences and ambiguous pairs each average covers."""
    usable = _usable(runs)
    return (
        usable.groupby(["mode", "level", "matcher"], as_index=False)
        .agg(
            runs=("pair_id", "size"),
            pairs=("pair_id", "nunique"),
            n_gt_sum=("n_gt", "sum"),
            n_gt_min=("n_gt", "min"),
            n_gt_max=("n_gt", "max"),
            n_gt_ambiguous=("n_gt_ambiguous", "sum"),
            n_gt_collapsed=("n_gt_collapsed", "sum"),
            n_traps_ambiguous=("n_traps_ambiguous", "sum"),
        )
        .sort_values(["mode", "level", "matcher"])
    )


def one_to_one_metrics(predictions: pd.DataFrame, runs: pd.DataFrame) -> pd.DataFrame:
    """Recovery under a greedy one-to-one assignment, beside the raw ranked output.

    Raw output is the headline because it makes no decision the matcher did not make.
    Consumers usually need an assignment, though, so this resolves the ranked pairs
    score-descending, taking a pair only when neither column has been used yet. It is
    deterministic given the saved scores and rank order.
    """
    keys = ["seed", "mode", "level", "matcher", "pair_id"]
    grouped = (
        {key: cell for key, cell in predictions.groupby(keys, sort=False)}
        if not predictions.empty else {}
    )
    rows = []
    for _, run_row in runs[runs["status"].eq("ok")].iterrows():
        key = tuple(run_row[column] for column in keys)
        n_gt = int(run_row["n_gt"])
        if n_gt <= 0:
            continue
        cell = grouped.get(key)
        assigned: set[tuple[str, str]] = set()
        ground_truth: set[tuple[str, str]] = set()
        if cell is not None and not cell.empty:
            ranked = cell.sort_values("score", ascending=False, kind="stable")
            used_sources: set[str] = set()
            used_targets: set[str] = set()
            for row in ranked.itertuples(index=False):
                if row.source_column in used_sources or row.target_column in used_targets:
                    continue
                used_sources.add(row.source_column)
                used_targets.add(row.target_column)
                assigned.add((row.source_column, row.target_column))
                if row.is_ground_truth:
                    ground_truth.add((row.source_column, row.target_column))
        hits = assigned & ground_truth
        rows.append({
            "seed": key[0], "mode": key[1], "level": key[2], "matcher": key[3],
            "pair_id": key[4],
            "n_gt": n_gt,
            "n_assigned": len(assigned),
            "hits": len(hits),
            "recovery": len(hits) / n_gt,
            "precision": len(hits) / len(assigned) if assigned else 0.0,
        })
    per_run = pd.DataFrame(rows)
    if per_run.empty:
        return per_run
    return (
        per_run.groupby(["mode", "level", "matcher"], as_index=False)
        .agg(
            runs=("pair_id", "size"),
            recovery_one_to_one=("recovery", "mean"),
            precision_one_to_one=("precision", "mean"),
            mean_assigned=("n_assigned", "mean"),
        )
        .sort_values(["mode", "level", "matcher"])
    )


def headline_evidence(
    summary: pd.DataFrame, paired: pd.DataFrame, strata: pd.DataFrame,
    parity: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """One row per number the M5 report and deck state, with its source and denominator.

    Each value is read back from a written summary table with an explicit row selector, so
    a reviewer can check a sentence against a CSV row instead of a local run log.
    """
    rows: list[dict] = []
    empty = pd.DataFrame(columns=["mode", "level"])
    summary = summary if not summary.empty else empty
    paired = paired if not paired.empty else empty
    strata = strata if not strata.empty else empty

    def add(claim, source, selector, statistic, value, denominator):
        rows.append({"claim": claim, "source": source, "selector": selector,
                     "statistic": statistic, "value": value, "denominator": denominator})

    cumulative = summary[summary["mode"].eq("cumulative")]
    for _, row in cumulative.iterrows():
        add(f"Table 1: {row['matcher']} {row['level']}", "summary_by_matcher.csv",
            f"mode=cumulative,level={row['level']},matcher={row['matcher']}",
            "pair-weighted Recovery@1, mean over seeds", round(float(row["mean"]), 4),
            f"{int(row['seeds'])} seeds x {int(row['pairs'])} pairs")
    for _, row in paired[paired["mode"].eq("cumulative")].iterrows():
        selector = (f"mode=cumulative,level={row['level']},treatment={row['treatment']},"
                    f"control={row['control']}")
        denominator = (f"{int(row['seeds'])} seeds; {row['mean_pairs']:.1f} pairs and "
                       f"{row['mean_correspondences']:.1f} correspondences per seed")
        base = f"Table 2: {row['treatment']} - {row['control']} {row['level']}"
        add(base + " mean", "paired_differences.csv", selector,
            "pair-weighted paired difference, mean over seeds", round(float(row["mean"]), 4),
            denominator)
        add(base + " range", "paired_differences.csv", selector, "seed min / max",
            f"{row['min']:.4f} / {row['max']:.4f}", denominator)
        add(base + " signs", "paired_differences.csv", selector, "+/0/- seeds",
            f"{int(row['n_positive'])}/{int(row['n_zero'])}/{int(row['n_negative'])}",
            denominator)
        add(base + " corr.-weighted", "paired_differences.csv", selector,
            "correspondence-weighted paired difference, mean over seeds",
            round(float(row["correspondence_weighted_mean"]), 4), denominator)
    l2 = strata[strata["mode"].eq("cumulative") & strata["level"].eq("L2")]
    for _, row in l2.iterrows():
        add(f"Table 3: {row['matcher']} {row['stratum']}", "strata.csv",
            f"mode=cumulative,level=L2,matcher={row['matcher']},stratum={row['stratum']}",
            "correspondence-weighted Recovery@1",
            None if not row["available"] else round(float(row["recovery"]), 4),
            f"{row['n_gt']:.0f} correspondences per seed" if row["available"] else "unavailable")
    if parity is not None and not parity.empty:
        add("COMA-parity control equals Valentine COMA", "coma_parity_check.csv", "all rows",
            "run keys with identical ranked output and scores",
            f"{int(parity['parity'].sum())}/{len(parity)}",
            f"{int(parity['n_predictions'].fillna(0).sum())} ranked rows per matcher")
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------ parity

PARITY_TOL = 1e-12


def coma_parity(
    runs: pd.DataFrame,
    predictions: pd.DataFrame,
    control: str = "normalised_coma_no_cleanup",
    reference: str = "coma",
) -> pd.DataFrame:
    """Check, run by run, that the all-cleanup-off control reproduced Valentine COMA.

    For every (seed, mode, pair, level) both runs must have the same status, and when both
    succeeded the same ranked output: the same (source, target, rank) rows in the same
    order, scores within ``PARITY_TOL``, and equal headline score columns. One row per run
    key; ``parity`` is False wherever anything differs.
    """
    keys = ["seed", "mode", "pair_id", "level"]
    pred_cols = ["source_column", "target_column", "rank"]
    result_cols = [c for c in SCORE_COLUMNS if c not in {"status", "error"}]
    by_run = {
        key: cell.sort_values(["source_column", "rank", "target_column"], kind="stable")
        for key, cell in predictions[predictions["matcher"].isin({control, reference})]
        .groupby(keys + ["matcher"], sort=False)
    } if not predictions.empty else {}
    left = runs[runs["matcher"] == reference].set_index(keys)
    right = runs[runs["matcher"] == control].set_index(keys)
    rows = []
    for key in sorted(set(left.index) | set(right.index)):
        row = dict(zip(keys, key, strict=True))
        if key not in left.index or key not in right.index:
            rows.append({**row, "status_equal": False, "n_predictions": None,
                         "predictions_equal": False, "max_score_diff": None,
                         "results_equal": False, "parity": False})
            continue
        lrow, rrow = left.loc[key], right.loc[key]
        status_equal = lrow["status"] == rrow["status"]
        lpred = by_run.get((*key, reference), pd.DataFrame(columns=pred_cols + ["score"]))
        rpred = by_run.get((*key, control), pd.DataFrame(columns=pred_cols + ["score"]))
        same_rows = (
            len(lpred) == len(rpred)
            and lpred[pred_cols].reset_index(drop=True).astype(str)
            .equals(rpred[pred_cols].reset_index(drop=True).astype(str))
        )
        max_diff = (
            float(abs(lpred["score"].to_numpy() - rpred["score"].to_numpy()).max())
            if same_rows and len(lpred) else 0.0
        )
        results_equal = all(
            (pd.isna(lrow[c]) and pd.isna(rrow[c]))
            or (
                abs(float(lrow[c]) - float(rrow[c])) <= PARITY_TOL
                if is_number(lrow[c]) and is_number(rrow[c]) else lrow[c] == rrow[c]
            )
            for c in result_cols
        )
        predictions_equal = same_rows and max_diff <= PARITY_TOL
        rows.append({
            **row,
            "status_equal": bool(status_equal),
            "n_predictions": len(lpred),
            "predictions_equal": bool(predictions_equal),
            "max_score_diff": max_diff,
            "results_equal": bool(results_equal),
            "parity": bool(status_equal and predictions_equal and results_equal),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------- reproduce


def check_reproduction(reference: Path, new: Path) -> pd.DataFrame:
    """Compare a fresh seed-42 run with the checked-in M4 CSVs.

    Row identity and every score column must match exactly; timing and the M5-only
    bookkeeping columns are excluded because they cannot be equal.
    """
    ignore = {"runtime_s", "seed", "sampling", "n_rows_a", "n_rows_b", "n_traps",
              "n_column_pairs", "chance_at_1"}
    keys = ["dataset", "table_a", "table_b", "level", "matcher"]
    rows = []
    for mode in ("attribution", "cumulative"):
        ref = pd.read_csv(reference / f"results_{mode}.csv").set_index(keys).sort_index()
        got = pd.read_csv(new / f"results_{mode}.csv").set_index(keys).sort_index()
        common = [c for c in ref.columns if c in got.columns and c not in ignore]
        identical_identity = ref.index.equals(got.index)
        differing = []
        if identical_identity:
            for column in common:
                left, right = ref[column], got[column]
                if left.dtype.kind in "fi" or right.dtype.kind in "fi":
                    same = ((left - right).abs() <= 1e-12) | (left.isna() & right.isna())
                else:
                    same = (left == right) | (left.isna() & right.isna())
                if not bool(same.all()):
                    differing.append(column)
        rows.append({
            "mode": mode,
            "reference_rows": len(ref),
            "new_rows": len(got),
            "identity_equal": identical_identity,
            "compared_columns": len(common),
            "differing_columns": ",".join(differing) or None,
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, default=PROTOCOL)
    parser.add_argument("--out", type=Path, default=OUT)
    sub = parser.add_subparsers(dest="command", required=True)

    grid = sub.add_parser("grid", help="run the seeded grid, resuming finished seeds")
    grid.add_argument("--seeds", nargs="*", type=int)
    grid.add_argument("--force", action="store_true", help="rerun seeds already on disk")

    summary_cmd = sub.add_parser("summarize", help="write summary CSVs from the per-seed runs")
    summary_cmd.add_argument(
        "--allow-incomplete", action="store_true",
        help="summarize a grid that failed the completeness/protocol-hash check",
    )
    sub.add_parser("verify", help="check grid completeness and protocol hashes")
    sub.add_parser(
        "parity", help="check that the all-cleanup-off control reproduced Valentine COMA",
    )

    repro = sub.add_parser("reproduce", help="check a seed-42 run against the M4 reference")
    repro.add_argument("--reference", type=Path, default=Path("evaluation/m4"))
    repro.add_argument("--new", type=Path, required=True)

    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    if args.command == "grid":
        seeds = run_grid(args.protocol, args.out, args.seeds, args.force)
        print(f"[done] {len(seeds)} seeds: {seeds}")
        return 0

    if args.command == "reproduce":
        result = check_reproduction(args.reference, args.new)
        print(result.to_string(index=False))
        return 0 if bool(result["identity_equal"].all()) and not result["differing_columns"].any() else 1

    if args.command == "parity":
        check = coma_parity(load_runs(args.out), load_predictions(args.out))
        check.to_csv(args.out / "coma_parity_check.csv", index=False)
        failed = check[~check["parity"]]
        print(f"[out ] {args.out / 'coma_parity_check.csv'}  ({len(check)} run keys, "
              f"{len(failed)} without parity, "
              f"{int(check['n_predictions'].fillna(0).sum())} ranked rows per matcher)")
        if not failed.empty:
            print(failed.head(20).to_string(index=False))
        return 0 if failed.empty and not check.empty else 1

    check = verify_grid(args.out, args.protocol)
    print(check.to_string(index=False))
    valid = grid_is_valid(check)
    if args.command == "verify":
        return 0 if valid else 1
    if not valid and not args.allow_incomplete:
        print("[fail] grid incomplete or protocol hash mismatch; "
              "rerun the missing seeds or pass --allow-incomplete")
        return 1

    runs = load_runs(args.out)
    runs.sort_values(KEYS).to_csv(args.out / "all_runs.csv", index=False)
    predictions = load_predictions(args.out)
    if not predictions.empty:
        predictions.to_csv(args.out / "all_predictions.csv", index=False)
        print(f"[out ] {args.out / 'all_predictions.csv'}  ({len(predictions)} rows)")
    protocol = load_protocol(args.protocol)
    comparisons = [tuple(pair) for pair in protocol["averaging"]["comparisons"]]
    frames = {
        "summary_by_matcher.csv": summary_by_matcher(runs),
        "strata.csv": stratum_summary(runs),
        "paired_differences.csv": paired_differences(runs, comparisons),
        "secondary_metrics.csv": secondary_metrics(predictions, runs),
        "one_to_one_metrics.csv": one_to_one_metrics(predictions, runs),
        "denominators.csv": denominators(runs),
        "sampling_summary.csv": sampling_summary(runs),
    }
    parity_path = args.out / "coma_parity_check.csv"
    frames["headline_evidence.csv"] = headline_evidence(
        frames["summary_by_matcher.csv"], frames["paired_differences.csv"],
        frames["strata.csv"],
        pd.read_csv(parity_path) if parity_path.exists() else None,
    )
    for name, frame in frames.items():
        frame.to_csv(args.out / name, index=False)
        print(f"[out ] {args.out / name}  ({len(frame)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
