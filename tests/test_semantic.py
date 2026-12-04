"""The semantic instance signal, tested with a fake encoder so torch is not required."""

import pytest

from swsn.extension.semantic import SemanticComa, directional_score

VECTORS = {
    # Portuguese and English categories that mean the same thing, in a 2-D toy space.
    "beleza saude": [1.0, 0.0],
    "health beauty": [0.98, 0.2],
    "esporte lazer": [0.0, 1.0],
    "sports leisure": [0.2, 0.98],
    "utilidades domesticas": [-1.0, 0.0],  # points away from everything useful
}


def fake_encoder(values: list[str]) -> list[list[float]]:
    return [VECTORS[value] for value in values]


def test_directional_score_is_symmetric_and_clipped_at_zero():
    left = [[1.0, 0.0]]
    right = [[0.9, 0.1]]
    assert directional_score(left, right) == pytest.approx(directional_score(right, left))
    assert directional_score([[1.0, 0.0]], [[-1.0, 0.0]]) == 0.0
    assert directional_score([], right) == 0.0


def test_semantic_score_rescues_a_translation_and_keeps_jaccard_visible():
    matcher = SemanticComa(encoder=fake_encoder, schema_weight=0.5, instance_weight=0.5)
    score, details = matcher._value_score(
        frozenset({"beleza saude"}), frozenset({"health beauty"})
    )
    assert details["jaccard"] == 0.0
    assert details["semantic"] > 0.9
    assert score == details["semantic"]


def test_jaccard_wins_when_the_embedding_is_weaker():
    matcher = SemanticComa(encoder=fake_encoder, schema_weight=0.5, instance_weight=0.5)
    score, details = matcher._value_score(
        frozenset({"beleza saude", "esporte lazer"}),
        frozenset({"beleza saude", "esporte lazer"}),
    )
    assert details["jaccard"] == 1.0
    assert score == 1.0


def test_wide_columns_keep_the_plain_jaccard_signal():
    matcher = SemanticComa(encoder=fake_encoder, categorical_max_distinct=2, schema_weight=0.5,
                           instance_weight=0.5)
    _, details = matcher._value_score(
        frozenset({"beleza saude", "esporte lazer", "x"}), frozenset({"health beauty"})
    )
    assert details["semantic"] is None
