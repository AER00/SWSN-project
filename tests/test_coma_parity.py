"""Parity between the all-cleanup-off control and Valentine COMA.

Contract (M5 protocol v3, ``normalised_coma_no_cleanup``): on the same inputs the control
returns exactly the column pairs Valentine ``Coma(use_instances=True)`` returns, in the same
order, with scores equal within ``SCORE_TOL`` and the same per-signal details. Order matters
because the benchmark ranks with a stable sort, so ties keep the matcher's output order.
Missing values (``None``, ``NaN``, ``pd.NA``) and empty strings are dropped before scoring,
as COMA drops them; a column left with no values scores 0 on the instance signal.
"""

import math
import random

import numpy as np
import pandas as pd
import pytest
from valentine import valentine_match
from valentine.algorithms import Coma

from swsn.extension.coma_parity import CanonicalComa, no_cleanup
from swsn.extension.config import CanonicalisationConfig
from swsn.probe import build_matcher
from swsn.run_benchmark import _extension_matchers

SCORE_TOL = 1e-12


def _coma():
    return Coma(use_instances=True)


def _control():
    return build_matcher("normalised_coma_no_cleanup", {})


def assert_parity(frames, names=None, **match_kwargs):
    expected = valentine_match(frames, _coma(), df_names=names, **match_kwargs)
    actual = valentine_match(frames, _control(), df_names=names, **match_kwargs)

    assert list(actual.keys()) == list(expected.keys())
    for pair, score in expected.items():
        assert math.isclose(actual[pair], score, rel_tol=0.0, abs_tol=SCORE_TOL), pair
    assert actual.details == expected.details
    return expected


def test_registered_control_is_the_coma_parity_matcher():
    matcher = _control()
    assert isinstance(matcher, CanonicalComa)
    assert matcher.config.enabled() == ()


def test_exact_names():
    source = pd.DataFrame({
        "order_id": ["a1", "a2", "a3"],
        "price": [10.5, 20.0, 3.25],
        "status": ["delivered", "shipped", "delivered"],
    })
    target = pd.DataFrame({
        "order_id": ["a1", "a2", "a9"],
        "price": [10.5, 7.0, 3.25],
        "status": ["shipped", "delivered", "canceled"],
    })
    matches = assert_parity([source, target], ["a", "b"])
    assert matches  # the case is non-trivial: COMA proposes pairs


def test_renamed_columns():
    source = pd.DataFrame({
        "amount": ["10.50", "20.00", "3.25"],
        "customer_city": ["sao paulo", "rio de janeiro", "curitiba"],
    })
    target = pd.DataFrame({
        "charge": ["10.50", "20.00", "9.99"],
        "town": ["sao paulo", "curitiba", "recife"],
        "unrelated": ["x", "y", "z"],
    })
    assert_parity([source, target], ["orders", "payments"])


def test_tied_candidates_keep_comas_order():
    # Two target columns are indistinguishable from the source column on both signals.
    source = pd.DataFrame({"code": ["red", "blue", "green"]})
    target = pd.DataFrame({"left": ["red", "blue", "green"], "right": ["red", "blue", "green"]})
    matches = assert_parity([source, target], ["s", "t"])

    scores = list(matches.values())
    assert len(scores) == 2 and scores[0] == scores[1]


def test_empty_and_missing_values():
    source = pd.DataFrame({
        "all_missing": [None, np.nan, pd.NA, None],
        "blank": ["", "", "", ""],
        "mixed": ["x", None, "", "y"],
        "numbers": [1.0, np.nan, 3.0, np.nan],
    })
    target = pd.DataFrame({
        "all_missing": [np.nan, np.nan, np.nan, np.nan],
        "mixed": ["y", "", None, "z"],
        "numbers": [np.nan, 3.0, 1.0, 2.0],
    })
    assert_parity([source, target], ["s", "t"])


def test_columns_without_instances_and_sampling_disabled():
    frames = [pd.DataFrame({"name": ["ana", "bo"]}), pd.DataFrame({"name_x": ["ana", "cy"]})]
    assert_parity(frames, ["s", "t"], instance_sample_size=0)


def test_three_tables_share_one_corpus():
    frames = [
        pd.DataFrame({"city": ["porto", "lisboa"], "zip": ["4000", "1000"]}),
        pd.DataFrame({"town": ["porto", "braga"], "postcode": ["4000", "4700"]}),
        pd.DataFrame({"municipality": ["lisboa", "braga"], "cep": ["1000", "4700"]}),
    ]
    assert_parity(frames, ["one", "two", "three"])


def test_benchmark_orientation_clean_target_first():
    # run_pair matches [clean B, corrupted A]; the control must agree in that order too.
    clean = pd.DataFrame({"product_id": ["1", "2", "3"], "aisle_id": ["10", "11", "12"]})
    dirty = pd.DataFrame({"PRODUCT ID": ["1", "2", "N/A"], "aisle": ["10", "11", "999"]})
    assert_parity([clean, dirty], ["products", "aisles"])


@pytest.mark.parametrize("seed", range(20))
def test_random_frames(seed):
    rng = random.Random(seed)
    vocabulary = ["alpha", "beta", "gamma", "delta", "1", "2", "3.5", "2024-01-01", "", None]
    names = ["id", "name", "value", "date", "code", "city", "amount", "kind"]

    def frame():
        columns = rng.sample(names, rng.randint(1, 5))
        rows = rng.randint(1, 8)
        return pd.DataFrame({
            column: [rng.choice(vocabulary) for _ in range(rows)] for column in columns
        })

    assert_parity([frame(), frame()], ["s", "t"])


def test_cleanup_switches_change_only_the_instance_values():
    # TF-IDF needs more than two documents to give any token a nonzero IDF.
    source = pd.DataFrame({"amount": ["R$1.234,50", "R$20,00", "R$7,25", "N/A"]})
    target = pd.DataFrame({
        "charge": ["1234.5", "20", "7.25", "unknown"],
        "note": ["blue", "green", "red", "pink"],
    })
    names = ["orders", "payments"]

    raw = valentine_match([source, target], CanonicalComa(no_cleanup()), df_names=names)
    cleaned = valentine_match(
        [source, target], CanonicalComa(CanonicalisationConfig()), df_names=names
    )
    pair = next(iter(cleaned))

    assert cleaned.get_details(pair) == {"NameCM": 0.0, "InstancesCM": pytest.approx(1.0)}
    assert raw.get_details(pair)["InstancesCM"] < 0.5


def test_extension_grid_passes_no_normalised_params_to_the_control():
    protocol = {
        "matchers": [
            {"id": "coma", "class": "valentine.algorithms.Coma", "params": {"use_instances": True}},
            {"id": "jaccard", "class": "valentine.algorithms.JaccardDistanceMatcher"},
        ],
        "extension_ablation": {
            "switch_off_one_at_a_time": ["dates"],
            "all_off_variant": "normalised_coma_no_cleanup",
            "compare_against": ["valentine.Coma", "valentine.JaccardDistanceMatcher"],
        },
        "sampling": {"distinct_values_for_similarity": 1000},
    }
    entries = {entry["id"]: entry for entry in _extension_matchers(protocol, seed=7)}

    assert entries["normalised_coma_no_cleanup"]["params"] == {}
    assert entries["normalised_coma"]["params"] == {"max_distinct_values": 1000, "seed": 7}
    for entry in entries.values():
        build_matcher(entry["id"], entry.get("params"))


def test_historical_jaccard_variant_is_still_buildable():
    from swsn.extension.matcher import NormalisedComa

    matcher = build_matcher("normalised_coma_jaccard_no_cleanup", {"seed": 42})
    assert isinstance(matcher, NormalisedComa)
    assert matcher.config.enabled() == ()


def _toy_schema_and_tables():
    schema = {
        "tables": {
            "orders": {
                "columns": ["order_id", "customer_id", "amount"],
                "references": [
                    {"column": "customer_id", "table": "customers",
                     "column_ref": "customer_id", "stratum": "S1"},
                ],
            },
            "customers": {"columns": ["customer_id", "name", "credit"]},
        },
        "traps": [],
    }
    ids = [f"c{i:03d}" for i in range(30)]
    tables = {
        "orders": pd.DataFrame({
            "order_id": [f"o{i}" for i in range(30)],
            "customer_id": ids,
            "amount": [f"{i * 1.5:.2f}" for i in range(30)],
        }),
        "customers": pd.DataFrame({
            "customer_id": ids,
            "name": [f"name {i}" for i in range(30)],
            "credit": [f"{i * 1.5:.2f}" for i in range(30)],
        }),
    }
    return schema, tables


def test_grid_parity_check_passes_on_corrupted_benchmark_runs():
    from swsn.benchmark import run_pair
    from swsn.m5 import coma_parity

    schema, tables = _toy_schema_and_tables()
    runs, predictions = [], []
    for cumulative in (False, True):
        collected: list[dict] = []
        frame = run_pair(
            "toy", "orders", "customers", schema, tables,
            matcher_ids=["coma", "normalised_coma_no_cleanup"],
            levels=["L0", "L1", "L2", "L3", "L4"], max_rows=30, seed=42,
            join_key=("customer_id", "customer_id"), cumulative=cumulative,
            collect_predictions=collected, warmup=False,
            # as the protocol declares it; a bare Coma() would run without instances
            matcher_params={"coma": {"use_instances": True}},
        )
        runs.append(frame)
        predictions.extend(collected)
    runs = pd.concat(runs, ignore_index=True).assign(seed=42, pair_id="toy")
    predictions = pd.DataFrame(predictions).assign(seed=42, pair_id="toy")

    check = coma_parity(runs, predictions)

    assert len(check) == 10
    assert check["parity"].all(), check


def test_grid_parity_check_flags_a_divergent_control():
    from swsn.m5 import coma_parity

    base = {"seed": 42, "mode": "cumulative", "pair_id": "p", "level": "L2", "status": "ok",
            "error": None, "n_gt": 1, "recovery_at_1": 1.0, "recovery_at_3": 1.0,
            "precision": 1.0, "recall": 1.0, "f1": 1.0, "trap_hits": 0, "n_predicted": 1,
            "n_target_columns": 2}
    runs = pd.DataFrame([{**base, "matcher": "coma"},
                         {**base, "matcher": "normalised_coma_no_cleanup"}])
    pred = {"seed": 42, "mode": "cumulative", "pair_id": "p", "level": "L2",
            "source_column": "a", "target_column": "b", "rank": 1}
    predictions = pd.DataFrame([
        {**pred, "matcher": "coma", "score": 0.5},
        {**pred, "matcher": "normalised_coma_no_cleanup", "score": 0.5 + 1e-9},
    ])

    check = coma_parity(runs, predictions)

    assert not check["parity"].any()
    assert check["max_score_diff"].iloc[0] == pytest.approx(1e-9)
