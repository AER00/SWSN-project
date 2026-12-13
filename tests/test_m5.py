"""The M5 protocol and grid are declared before results, so they have to be checkable."""

from pathlib import Path

import pandas as pd
import pytest

from swsn.benchmark import run_pair
from swsn.m5 import paired_differences, secondary_metrics, stratum_summary, summary_by_matcher
from swsn.probe import build_matcher, load_protocol
from swsn.run_benchmark import _extension_matchers

M5 = Path("evaluation/m5/protocol.yaml")


def test_m5_protocol_parses_and_declares_ten_seeds_first():
    protocol = load_protocol(M5)
    assert protocol["version"] >= 1
    assert protocol["seeds"] == list(range(42, 52))
    assert protocol["status"] == "corrected"


def test_grid_is_the_declared_size():
    protocol = load_protocol(M5)
    entries = _extension_matchers(protocol)
    cells = (
        len(protocol["seeds"])
        * len(protocol["pairs"])
        * len(protocol["sets"]["c_syn"]["levels"])
        * len(entries)
        * len(protocol["modes"])
    )
    assert len(entries) == 8
    assert cells == 9600


def test_every_m5_matcher_builds_and_the_all_off_variant_disables_every_switch():
    protocol = load_protocol(M5)
    for entry in _extension_matchers(protocol):
        assert build_matcher(entry["id"], entry["params"]) is not None

    entries = {e["id"]: e for e in _extension_matchers(protocol)}
    full = build_matcher("normalised_coma", entries["normalised_coma"]["params"])
    bare = build_matcher(
        "normalised_coma_no_cleanup", entries["normalised_coma_no_cleanup"]["params"]
    )
    assert set(full.config.enabled()) == {
        "case_and_punctuation", "dates", "numbers_and_units", "sentinels_and_nulls",
    }
    assert bare.config.enabled() == ()
    # Protocol v3: the all-off control is the COMA-parity control. It takes Valentine
    # COMA's scorer and selection, not NormalisedComa's, so its settings must be the ones
    # the protocol runs COMA with (output parity is in tests/test_coma_parity.py).
    from swsn.extension.coma_parity import CanonicalComa

    assert isinstance(bare, CanonicalComa)
    coma = next(entry for entry in protocol["matchers"] if entry["id"] == "coma")
    assert coma["params"] == {"use_instances": True}
    assert (bare.max_n, bare.delta, bare.threshold, bare.instance_weight) == (0, 0.15, 0.0, 1.0)


def test_seed_override_reaches_the_distinct_value_stage():
    protocol = load_protocol(M5)
    entries = {e["id"]: e for e in _extension_matchers(protocol, seed=47)}
    matcher = build_matcher("normalised_coma", entries["normalised_coma"]["params"])
    assert matcher.seed == 47


def _runs(rows):
    frame = pd.DataFrame(rows)
    for column in ("n_gt_S1", "recovery_at_1_S1", "n_gt_S2", "recovery_at_1_S2",
                   "n_gt_S3", "recovery_at_1_S3"):
        if column not in frame:
            frame[column] = None
    frame["recovery_at_1_degenerate"] = frame.get("recovery_at_1_degenerate", False)
    frame["mode"] = frame.get("mode", "cumulative")
    frame["level"] = frame.get("level", "L2")
    return frame


def test_paired_difference_uses_common_pairs_only():
    good = 1.0
    rows = [
        {"seed": 42, "pair_id": "p1", "matcher": "normalised_coma", "n_gt": 1,
         "recovery_at_1": good, "status": "ok", "recovery_at_1_S1": 1.0, "n_gt_S1": 1},
        {"seed": 42, "pair_id": "p1", "matcher": "coma", "n_gt": 1,
         "recovery_at_1": 0.0, "status": "ok", "recovery_at_1_S1": 0.0, "n_gt_S1": 1},
        # control failed on p2, so p2 cannot contribute a paired difference
        {"seed": 42, "pair_id": "p2", "matcher": "normalised_coma", "n_gt": 3,
         "recovery_at_1": 1.0, "status": "ok", "recovery_at_1_S2": 1.0, "n_gt_S2": 3},
        {"seed": 42, "pair_id": "p2", "matcher": "coma", "n_gt": 0,
         "recovery_at_1": 0.0, "status": "error", "recovery_at_1_S2": None, "n_gt_S2": None},
    ]
    result = paired_differences(_runs(rows), [("normalised_coma", "coma")])
    row = result.iloc[0]
    assert row["mean_pairs"] == 1
    assert row["mean"] == 1.0
    assert row["seeds"] == 1


def test_paired_difference_weights_pairs_and_correspondences_differently():
    rows = [
        # p1: one correspondence, treatment wins
        {"seed": 42, "pair_id": "p1", "matcher": "normalised_coma", "n_gt": 1,
         "recovery_at_1": 1.0, "status": "ok"},
        {"seed": 42, "pair_id": "p1", "matcher": "coma", "n_gt": 1,
         "recovery_at_1": 0.0, "status": "ok"},
        # p2: three correspondences, control wins
        {"seed": 42, "pair_id": "p2", "matcher": "normalised_coma", "n_gt": 3,
         "recovery_at_1": 0.0, "status": "ok"},
        {"seed": 42, "pair_id": "p2", "matcher": "coma", "n_gt": 3,
         "recovery_at_1": 1.0, "status": "ok"},
    ]
    row = paired_differences(_runs(rows), [("normalised_coma", "coma")]).iloc[0]
    assert row["mean"] == pytest.approx(0.0)            # (+1 and -1) / 2
    assert row["correspondence_weighted_mean"] == pytest.approx(-0.5)  # (1 - 3) / 4
    assert row["n_zero"] == 1


def test_summary_averages_over_seeds_and_excludes_degenerate_recovery():
    rows = [
        {"seed": 42, "pair_id": "p1", "matcher": "coma", "n_gt": 1,
         "recovery_at_1": 1.0, "status": "ok", "recovery_at_1_degenerate": False},
        {"seed": 43, "pair_id": "p1", "matcher": "coma", "n_gt": 1,
         "recovery_at_1": 0.0, "status": "ok", "recovery_at_1_degenerate": False},
        {"seed": 43, "pair_id": "p2", "matcher": "coma", "n_gt": 1,
         "recovery_at_1": 1.0, "status": "ok", "recovery_at_1_degenerate": True},
    ]
    frame = _runs(rows)
    summary = summary_by_matcher(frame)
    assert summary.iloc[0]["seeds"] == 2
    assert summary.iloc[0]["mean"] == pytest.approx(0.5)  # seed means 1.0 and 0.0
    assert summary.iloc[0]["min"] == 0.0
    assert summary.iloc[0]["max"] == 1.0


def test_stratum_summary_counts_declared_positive_strata_with_ambiguity():
    rows = [
        {
            "seed": 42,
            "pair_id": "p1",
            "matcher": "normalised_coma",
            "mode": "cumulative",
            "level": "L2",
            "status": "ok",
            "n_gt": 2,
            "n_gt_S1": 2,
            "n_gt_S2": 1,
            "n_gt_ambiguous": 1,
            "recovery_at_1_S1": 1.0,
            "recovery_at_1_S2": 0.0,
            "recovery_at_1_degenerate": False,
        }
    ]
    summary = stratum_summary(pd.DataFrame(rows))
    s1 = summary[(summary["stratum"] == "S1")].iloc[0]
    s2 = summary[(summary["stratum"] == "S2")].iloc[0]
    assert s1["available"]
    assert s1["n_gt"] == 2
    assert s1["recovery"] == 1.0
    assert s2["available"]
    assert s2["recovery"] == 0.0


def test_predictions_are_ranked_per_source_and_flagged():
    schema = {
        "dataset": "toy",
        "tables": {
            "orders": {
                "columns": ["order_id", "customer_id"],
                "references": [
                    {"column": "customer_id", "table": "customers",
                     "column_ref": "customer_id", "stratum": "S1"},
                ],
            },
            "customers": {"columns": ["customer_id", "name"]},
        },
        "traps": [
            {"table_a": "orders", "col_a": "order_id", "table_b": "customers",
             "col_b": "customer_id", "note": "both identifier-shaped"},
        ],
    }
    ids = [f"c{i:03d}" for i in range(20)]
    tables = {
        "orders": pd.DataFrame({"order_id": [f"o{i}" for i in range(20)], "customer_id": ids}),
        "customers": pd.DataFrame({"customer_id": ids, "name": [f"n{i}" for i in range(20)]}),
    }
    collected: list[dict] = []
    run_pair(
        "toy", "orders", "customers", schema, tables,
        matcher_ids=["jaccard"], levels=["L0"], max_rows=20,
        join_key=("customer_id", "customer_id"), collect_predictions=collected,
    )
    frame = pd.DataFrame(collected)
    assert not frame.empty
    assert set(frame.columns) >= {
        "source_column", "target_column", "score", "rank",
        "is_ground_truth", "stratum", "is_trap",
    }
    # Ranks restart at 1 for every source column.
    assert (frame.groupby("source_column")["rank"].min() == 1).all()
    assert frame["is_ground_truth"].any()


def test_secondary_metrics_read_the_ranked_output():
    runs = _runs([
        {"seed": 42, "pair_id": "p1", "matcher": "m", "n_gt": 1, "recovery_at_1": 1.0,
         "status": "ok"},
    ])
    predictions = pd.DataFrame([
        {"seed": 42, "mode": "cumulative", "level": "L2", "matcher": "m", "pair_id": "p1",
         "source_column": "a", "target_column": "b", "score": 0.9, "rank": 1,
         "is_ground_truth": True},
        {"seed": 42, "mode": "cumulative", "level": "L2", "matcher": "m", "pair_id": "p1",
         "source_column": "a", "target_column": "c", "score": 0.4, "rank": 2,
         "is_ground_truth": False},
    ])
    out = secondary_metrics(predictions, runs).iloc[0]
    assert out["recall_at_gt_size"] == 1.0
    assert out["mrr"] == 1.0
    assert out["precision_top_10"] == 1.0  # ceil(0.1 x 2) = 1 and the top pair is correct


def test_run_records_seed_stage_and_count_fields():
    schema = {
        "dataset": "toy",
        "tables": {
            "orders": {
                "columns": ["order_id", "customer_id"],
                "references": [
                    {"column": "customer_id", "table": "customers",
                     "column_ref": "customer_id", "stratum": "S1"},
                ],
            },
            "customers": {"columns": ["customer_id", "name"]},
        },
        "traps": [
            {"table_a": "orders", "col_a": "order_id", "table_b": "customers",
             "col_b": "customer_id", "note": "both identifier-shaped"},
        ],
    }
    ids = [f"c{i:03d}" for i in range(20)]
    tables = {
        "orders": pd.DataFrame({"order_id": [f"o{i}" for i in range(20)], "customer_id": ids}),
        "customers": pd.DataFrame({"customer_id": ids, "name": [f"n{i}" for i in range(20)]}),
    }
    frame = run_pair(
        "toy", "orders", "customers", schema, tables,
        matcher_ids=["jaccard"], levels=["L0"], max_rows=20,
        join_key=("customer_id", "customer_id"),
    )
    row = frame.iloc[0]
    assert row["sampling"] == "join_key"
    assert row["n_rows_a"] == 20 and row["n_rows_b"] == 20
    assert row["n_traps"] == 1
    assert row["n_column_pairs"] == 4


def test_headline_evidence_cites_a_source_row_for_each_number():
    from swsn.m5 import headline_evidence

    summary = pd.DataFrame([{"mode": "cumulative", "level": "L2", "matcher": "coma",
                             "seeds": 10, "pairs": 12, "mean": 0.49, "min": 0.3, "max": 0.6}])
    paired = pd.DataFrame([{
        "mode": "cumulative", "level": "L2", "treatment": "normalised_coma", "control": "coma",
        "seeds": 10, "mean": 0.006, "min": -0.2, "max": 0.2, "n_positive": 6, "n_zero": 0,
        "n_negative": 4, "correspondence_weighted_mean": -0.09, "mean_pairs": 12.0,
        "mean_correspondences": 18.0,
    }])
    strata = pd.DataFrame([
        {"mode": "cumulative", "level": "L2", "matcher": "coma", "stratum": "S1",
         "available": True, "n_gt": 11.0, "recovery": 0.47},
        {"mode": "cumulative", "level": "L2", "matcher": "coma", "stratum": "S3",
         "available": False, "n_gt": 0, "recovery": None},
    ])
    parity = pd.DataFrame({"parity": [True, True], "n_predictions": [3, 4]})

    evidence = headline_evidence(summary, paired, strata, parity)

    assert set(evidence["source"]) == {
        "summary_by_matcher.csv", "paired_differences.csv", "strata.csv",
        "coma_parity_check.csv",
    }
    assert evidence["selector"].notna().all() and evidence["denominator"].notna().all()
    unavailable = evidence[evidence["claim"].str.endswith("S3")].iloc[0]
    assert unavailable["value"] is None and unavailable["denominator"] == "unavailable"
    assert evidence.iloc[-1]["value"] == "2/2"
