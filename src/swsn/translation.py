"""Portuguese–English category retrieval on the Olist translation table.

    python -m swsn.translation            # embeddings, defaults to multilingual-e5-small
    python -m swsn.translation --lexical  # baselines only, no model download

The table has 71 rows and a unique Portuguese and English value in each. The experiment
treats the two columns as two independent vocabularies: rank every English label for
each Portuguese query and check where the documented translation lands. Row order is
used for scoring only — a shuffled-vocabulary control proves the rows are not doing the
work.

Preparation (declared in evaluation/m5/protocol.yaml): underscores become spaces and
whitespace is collapsed; accents are kept. The same preparation feeds the embedding
model and both lexical baselines, so the comparison is about the signal, not the parser.
"""

from __future__ import annotations

import argparse
import json
import random
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .extension.semantic import E5_REVISION

DEFAULT_FILE = Path("data/raw/olist/product_category_name_translation.csv")
MODEL = "intfloat/multilingual-e5-small"
OUT = Path("evaluation/m5")
CONTROLS = ("mapping_destroyed", "order_invariance")


def prepare(label: str) -> str:
    """Underscores to spaces, whitespace collapsed, case and accents untouched."""
    return " ".join(str(label).replace("_", " ").split())


def load_labels(path: Path = DEFAULT_FILE) -> pd.DataFrame:
    """Read the registry-pinned translation table (UTF-8 with BOM)."""
    frame = pd.read_csv(path, encoding="utf-8-sig")
    frame.columns = [column.strip() for column in frame.columns]
    expected = {"product_category_name", "product_category_name_english"}
    if set(frame.columns) != expected:
        raise ValueError(f"unexpected columns {list(frame.columns)}; expected {sorted(expected)}")
    if frame["product_category_name"].duplicated().any():
        raise ValueError("Portuguese vocabulary must be unique")
    if frame["product_category_name_english"].duplicated().any():
        raise ValueError("English vocabulary must be unique")
    return frame.rename(
        columns={"product_category_name": "pt", "product_category_name_english": "en"}
    )


# ---------------------------------------------------------------------- ranking


def rank_by_score(scores: list[float], targets: list[str]) -> list[tuple[str, float]]:
    """Descending score, ties broken by the target label in lexical order."""
    order = sorted(range(len(targets)), key=lambda i: (-scores[i], targets[i]))
    return [(targets[i], scores[i]) for i in order]


def score_matrix(queries: list[str], targets: list[str], scorer) -> list[list[float]]:
    return [[scorer(query, target) for target in targets] for query in queries]


def lexical_exact(query: str, target: str) -> float:
    """Exact equality after the declared preparation."""
    return 1.0 if prepare(query) == prepare(target) else 0.0


def lexical_ratio(query: str, target: str) -> float:
    from rapidfuzz import fuzz

    return fuzz.ratio(prepare(query), prepare(target)) / 100.0


def e5_scores(
    queries: list[str],
    targets: list[str],
    model_name: str = MODEL,
    revision: str | None = E5_REVISION,
) -> tuple[list[list[float]], dict]:
    """Encode both vocabularies once with the e5 query prefix and return cosine scores."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise SystemExit(
            "sentence-transformers is not installed; run `uv add --group embedding "
            "sentence-transformers` or use --lexical"
        ) from exc

    kwargs = {"revision": revision} if revision else {}
    model = SentenceTransformer(model_name, **kwargs)
    encoded = model.encode(
        [f"query: {prepare(value)}" for value in queries + targets],
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    left, right = encoded[: len(queries)], encoded[len(queries):]
    info = {
        "model": model_name,
        "revision": revision or getattr(model, "revision", None),
        # When the revision we asked for is already a commit sha (the pinned case), that
        # is the resolved revision; the model object does not always expose it.
        "commit_hash": _commit_hash(model) or revision,
    }
    return (left @ right.T).tolist(), info


def _commit_hash(model) -> str | None:
    """Record the resolved revision, not just the branch name we asked for."""
    for attribute in ("model_card_data", "_model_card_data"):
        card = getattr(model, attribute, None)
        commit = getattr(card, "_commit_hash", None) if card is not None else None
        if commit:
            return commit
    try:  # transformers keeps the resolved commit on the loaded config
        return getattr(model[0].auto_model.config, "_commit_hash", None)
    except (AttributeError, IndexError, TypeError):
        return None


# ------------------------------------------------------------------- evaluation


@dataclass
class RetrievalResult:
    name: str
    top1: int
    recall_at_3: int
    mrr: float
    n: int
    ties_at_top: int
    misses: int
    per_query: list[dict]

    def summary(self) -> dict:
        return {
            "method": self.name,
            "n": self.n,
            "top1": self.top1,
            "top1_rate": self.top1 / self.n if self.n else 0.0,
            "recall_at_3": self.recall_at_3,
            "recall_at_3_rate": self.recall_at_3 / self.n if self.n else 0.0,
            "mrr": self.mrr,
            "ties_at_top": self.ties_at_top,
            "misses": self.misses,
        }


def evaluate(name: str, scores: list[list[float]], truth: list[int],
             targets: list[str], queries: list[str]) -> RetrievalResult:
    per_query, top1, recall, rr, ties, misses = [], 0, 0, 0.0, 0, 0
    for row, correct in zip(scores, truth, strict=True):
        ranked = rank_by_score(row, targets)
        labels = [label for label, _ in ranked]
        zero_candidates = all(score == 0 for score in row)
        # A query with no candidate at all is a miss, not a lexical-order win: otherwise
        # an all-zero row would hand the top-1 to whichever label sorts first.
        rank = len(targets) + 1 if zero_candidates else labels.index(targets[correct]) + 1
        top_score = ranked[0][1]
        tie = (not zero_candidates) and (
            sum(1 for _, score in ranked if abs(score - top_score) <= 1e-12) > 1
        )
        top1 += (not zero_candidates) and rank == 1
        recall += (not zero_candidates) and rank <= 3
        rr += 0.0 if zero_candidates else 1.0 / rank
        ties += tie
        misses += zero_candidates
        per_query.append({
            "query": queries[len(per_query)],
            "truth": targets[correct],
            "rank": rank,
            "score": row[correct],
            "top1_label": labels[0],
            "top1_score": top_score,
            "gap": top_score - row[correct] if rank != 1 else 0.0,
            "tie_at_top": tie,
            "zero_candidates": zero_candidates,
        })
    return RetrievalResult(
        name=name, top1=top1, recall_at_3=recall, mrr=rr / len(scores) if scores else 0.0,
        n=len(scores), ties_at_top=ties, misses=misses, per_query=per_query,
    )


def run(
    path: Path = DEFAULT_FILE,
    model_name: str = MODEL,
    revision: str | None = None,
    lexical_only: bool = False,
    shuffle_seed: int | None = None,
    control: str = "mapping_destroyed",
) -> tuple[list[RetrievalResult], dict]:
    """Score the 71 queries aligned, or under one of the two protocol controls.

    ``mapping_destroyed`` permutes both vocabularies independently and scores each query
    against the label that happens to share its row: the negative control. ``order_invariance``
    applies the same permutations but keeps the true translation through an explicit
    label-to-position index, so scores and ranks must equal the aligned run's.
    """
    if control not in CONTROLS:
        raise ValueError(f"unknown control {control!r}; expected one of {CONTROLS}")
    frame = load_labels(path)
    queries = frame["pt"].tolist()
    targets = frame["en"].tolist()
    truth = list(range(len(frame)))  # row mapping, used for scoring only

    if shuffle_seed is not None:
        # Independent shuffles: if the aligned rows leaked the answer, retrieval would
        # stay high here. It must not.
        rng = random.Random(shuffle_seed)
        queries, targets = queries[:], targets[:]
        aligned = dict(zip(queries, targets, strict=True))
        rng.shuffle(queries)
        rng.shuffle(targets)
        if control == "order_invariance":
            position = {label: index for index, label in enumerate(targets)}
            truth = [position[aligned[query]] for query in queries]

    results = [
        evaluate("exact_normalised_equality", score_matrix(queries, targets, lexical_exact),
                 truth, targets, queries),
        evaluate("rapidfuzz_fuzz_ratio", score_matrix(queries, targets, lexical_ratio),
                 truth, targets, queries),
    ]
    info: dict = {"labels": len(frame)}
    if not lexical_only:
        e5, model_info = e5_scores(queries, targets, model_name, revision)
        info.update(model_info)
        results.append(evaluate("multilingual_e5", e5, truth, targets, queries))
    return results, info


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--revision", default=E5_REVISION, help="pinned model revision")
    parser.add_argument("--lexical", action="store_true", help="skip the embedding run")
    parser.add_argument("--shuffle-seed", type=int, default=None)
    parser.add_argument(
        "--control", choices=CONTROLS, default="mapping_destroyed",
        help="with --shuffle-seed: destroy the row mapping (negative control) or keep it "
             "(order-invariance control)",
    )
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)

    results, info = run(
        args.file, args.model, args.revision, args.lexical, args.shuffle_seed, args.control
    )
    args.out.mkdir(parents=True, exist_ok=True)
    suffix = ""
    if args.shuffle_seed is not None:
        suffix = (f"_shuffled{args.shuffle_seed}" if args.control == "mapping_destroyed"
                  else f"_order_invariant{args.shuffle_seed}")
    for result in results:
        pd.DataFrame(result.per_query).assign(method=result.name).to_csv(
            args.out / f"translation_{result.name}{suffix}.csv", index=False
        )
    summary = {
        "labels": info.get("labels"),
        "model": info.get("model"),
        "revision": info.get("revision"),
        "commit_hash": info.get("commit_hash"),
        "shuffle_seed": args.shuffle_seed,
        "control": args.control if args.shuffle_seed is not None else "aligned",
        "results": [result.summary() for result in results],
    }
    (args.out / f"translation_summary{suffix}.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    for result in results:
        row = result.summary()
        print(f"{row['method']:<28} top1 {row['top1']}/{row['n']}  "
              f"R@3 {row['recall_at_3']}/{row['n']}  MRR {row['mrr']:.3f}  "
              f"ties {row['ties_at_top']}  misses {row['misses']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
