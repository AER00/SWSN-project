"""The label-retrieval experiment is small enough to test without the embedding model."""

from pathlib import Path

import pytest

from swsn.translation import evaluate, load_labels, prepare, rank_by_score, run


@pytest.fixture
def labels_csv(tmp_path: Path) -> Path:
    path = tmp_path / "product_category_name_translation.csv"
    rows = [
        "product_category_name,product_category_name_english",
        "beleza_saude,health_beauty",
        "cama_mesa_banho,bed_bath_table",
        "esporte_lazer,sports_leisure",
    ]
    # write with a BOM on purpose: the registry-pinned file carries one
    path.write_text("﻿" + "\n".join(rows) + "\n", encoding="utf-8")
    return path


def test_prepare_replaces_underscores_and_collapses_whitespace():
    assert prepare("beleza_saude") == "beleza saude"
    assert prepare("  health  beauty ") == "health beauty"
    assert prepare("óculos_grau") == "óculos grau"  # accents are kept


def test_load_labels_handles_the_bom(labels_csv):
    frame = load_labels(labels_csv)
    assert list(frame.columns) == ["pt", "en"]
    assert len(frame) == 3
    assert frame.iloc[0]["pt"] == "beleza_saude"


def test_ties_are_broken_by_label_in_lexical_order():
    ranked = rank_by_score([0.5, 0.5, 1.0], ["b", "a", "c"])
    assert [label for label, _ in ranked] == ["c", "a", "b"]


def test_evaluate_counts_top1_misses_and_ties():
    targets = ["alpha", "beta"]
    scores = [
        [0.9, 0.1],  # correct at rank 1
        [0.0, 0.0],  # no candidates at all -> a miss
    ]
    result = evaluate("m", scores, [0, 1], targets, ["q1", "q2"])
    assert result.top1 == 1
    assert result.recall_at_3 == 1         # the zero row is a miss, not a lexical-order win
    assert result.misses == 1
    assert result.mrr == pytest.approx(0.5)  # a query with no candidate contributes 0
    assert result.per_query[1]["rank"] == 3  # len(targets) + 1: not ranked
    assert result.per_query[1]["tie_at_top"] is False


def test_lexical_baselines_find_only_the_exact_string(labels_csv):
    results, info = run(labels_csv, lexical_only=True)
    assert info == {"labels": 3}
    by_name = {result.name: result for result in results}
    exact = by_name["exact_normalised_equality"]
    # The English and Portuguese vocabularies share no strings, so every query misses.
    assert exact.top1 == 0
    assert exact.misses == 3
    assert set(by_name["rapidfuzz_fuzz_ratio"].per_query[0]) >= {
        "query", "truth", "rank", "top1_label", "gap",
    }


def test_shuffled_vocabularies_break_the_row_alignment(labels_csv):
    """The control the embedding run needs: shuffling one side independently must remove
    any answer that came from the row order rather than from the label text."""
    aligned = {r.name: r for r in run(labels_csv, lexical_only=True)[0]}
    shuffled = {r.name: r for r in run(labels_csv, lexical_only=True, shuffle_seed=1)[0]}
    exact = shuffled["exact_normalised_equality"]
    assert exact.top1 == 0
    assert exact.misses == len(exact.per_query)
    assert exact.per_query[0]["query"] != aligned["exact_normalised_equality"].per_query[0]["query"]


def test_order_invariance_control_keeps_the_mapping_and_the_metrics(tmp_path):
    path = tmp_path / "labels.csv"
    rows = ["product_category_name,product_category_name_english",
            "beleza_saude,health_beauty", "cama_mesa_banho,bed_bath_table",
            "esporte_lazer,sports_leisure", "moveis,moveis", "pcs,pcs",
            "bebes,baby", "telefonia,telephony"]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    aligned = {r.name: r for r in run(path, lexical_only=True)[0]}
    for seed in range(5):
        permuted = {r.name: r for r in run(path, lexical_only=True, shuffle_seed=seed,
                                           control="order_invariance")[0]}
        for name, result in aligned.items():
            other = permuted[name]
            assert (other.top1, other.recall_at_3, other.ties_at_top, other.misses) == (
                result.top1, result.recall_at_3, result.ties_at_top, result.misses)
            assert other.mrr == pytest.approx(result.mrr, abs=1e-12)
            by_query = {row["query"]: (row["truth"], row["rank"]) for row in result.per_query}
            assert {row["query"]: (row["truth"], row["rank"])
                    for row in other.per_query} == by_query


def test_unknown_translation_control_is_rejected(labels_csv):
    with pytest.raises(ValueError):
        run(labels_csv, lexical_only=True, shuffle_seed=1, control="nonsense")
