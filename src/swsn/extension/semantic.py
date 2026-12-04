"""NormalisedComa with a multilingual semantic instance signal.

This is the M5 column-level follow-up, gated in the protocol on the label-retrieval
experiment: if E5 beats both lexical baselines on the 71 Olist categories, the same
encoder scores category columns here.

Only categorical columns take part — a column is treated as categorical when it has at
most ``categorical_max_distinct`` canonical distinct values. Everything else keeps the
Jaccard instance signal unchanged, as do the name score, the 50/50 blend and the
median-positive candidate filter.

The pair score is the mean of the two directional best-match means (best match for each
value in A, and for each value in B), averaged and clipped to [0, 1]; an empty value set
scores 0. The experimental signal is ``max(Jaccard, semantic)`` — the embedding can only
add evidence, never remove it.
"""

from __future__ import annotations

from collections.abc import Callable

from .matcher import NormalisedComa, jaccard

# Pinned on 2026-11-23 from https://huggingface.co/api/models/intfloat/multilingual-e5-small
E5_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
E5_MODEL = "intfloat/multilingual-e5-small"


class E5Encoder:
    """Lazy, cached, CPU-friendly e5 encoder. Imports torch only when first used."""

    def __init__(self, model_name: str = E5_MODEL, revision: str = E5_REVISION) -> None:
        self.model_name = model_name
        self.revision = revision
        self._model = None
        self._cache: dict[str, list[float]] = {}

    def _load(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name, revision=self.revision)
        return self._model

    def __call__(self, values: list[str]) -> list[list[float]]:
        missing = [value for value in values if value not in self._cache]
        if missing:
            model = self._load()
            encoded = model.encode(
                [f"query: {value}" for value in missing],
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            for value, vector in zip(missing, encoded, strict=True):
                self._cache[value] = [float(x) for x in vector]
        return [self._cache[value] for value in values]


def directional_score(left: list[list[float]], right: list[list[float]]) -> float:
    """Mean of the best cosine per value in each direction, clipped at zero."""
    if not left or not right:
        return 0.0
    # Small vectors only: category columns are capped, so a plain loop is honest and
    # keeps this importable without numpy.
    forward = []
    for vector in left:
        forward.append(max(sum(a * b for a, b in zip(vector, other, strict=True))
                           for other in right))
    backward = []
    for vector in right:
        backward.append(max(sum(a * b for a, b in zip(vector, other, strict=True))
                            for other in left))
    forward = [max(score, 0.0) for score in forward]
    backward = [max(score, 0.0) for score in backward]
    return (sum(forward) / len(forward) + sum(backward) / len(backward)) / 2


class SemanticComa(NormalisedComa):
    """NormalisedComa with ``max(Jaccard, semantic)`` on categorical columns."""

    def __init__(
        self,
        encoder: Callable[[list[str]], list[list[float]]] | None = None,
        categorical_max_distinct: int = 50,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.encoder = encoder
        self.categorical_max_distinct = categorical_max_distinct

    def _is_categorical(self, values: frozenset[str]) -> bool:
        return 0 < len(values) <= self.categorical_max_distinct

    def _value_score(
        self, source_set: frozenset[str], target_set: frozenset[str]
    ) -> tuple[float, dict]:
        jaccard_score = jaccard(source_set, target_set)
        if (
            self.encoder is None
            or not self._is_categorical(source_set)
            or not self._is_categorical(target_set)
        ):
            return jaccard_score, {"jaccard": jaccard_score, "semantic": None}
        semantic = directional_score(
            self.encoder(sorted(source_set)), self.encoder(sorted(target_set))
        )
        return max(jaccard_score, semantic), {"jaccard": jaccard_score, "semantic": semantic}
