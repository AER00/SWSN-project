"""Valentine COMA scoring over canonicalised instance values: the COMA-parity control.

M5 v2 defined ``normalised_coma_no_cleanup`` as NormalisedComa with every cleanup switch
off. That variant still used NormalisedComa's own Jaccard instance signal and its
median-positive candidate filter, while Valentine COMA uses TF-IDF instance similarity and
bidirectional best-match (DIR_BOTH) selection. Comparing it with the full method therefore
moved two things at once, the cleanup and the scorer, and could not isolate cleanup.

``CanonicalComa`` keeps everything Valentine COMA does and changes only the instance
values it sees:

* name signal: COMA's ``NameCM`` (max of trigram and token Dice on the column name);
* instance signal: COMA's ``InstancesCM`` over one global TF-IDF corpus built from every
  column of every table in the call;
* combination: COMA's weighted average with weight 1.0 for each signal;
* selection: COMA's DIR_BOTH + SEL_MULTIPLE with ``max_n``, ``delta`` and ``threshold``.

Each instance value is passed through ``canonicalise_value`` with the configured
switches and dropped when it canonicalises to the empty string, exactly as COMA drops
``None`` and ``""``. With all four switches off ``canonicalise_value`` is ``str()``, so
the instance lists are COMA's own and the output is Valentine COMA's: the same column
pairs, the same scores, in the same order. That is the parity contract the regression
tests in ``tests/test_coma_parity.py`` check against ``valentine.algorithms.Coma``.
"""

from __future__ import annotations

from itertools import combinations

from valentine.algorithms import BaseMatcher, ColumnPair
from valentine.algorithms.coma.combination import weighted
from valentine.algorithms.coma.matchers import build_matchers
from valentine.algorithms.coma.schema import SchemaElement, SchemaGraph
from valentine.algorithms.coma.selection import select_both_multiple
from valentine.algorithms.coma.similarity.tfidf import TfidfCorpus
from valentine.algorithms.match import Match
from valentine.data_sources import BaseTable

from .canonicalise import canonicalise_value
from .config import COMPONENTS, CanonicalisationConfig

# Valentine COMA's defaults; the M5 protocol runs COMA as ``Coma(use_instances=True)``.
COMA_DELTA = 0.15
COMA_THRESHOLD = 0.0
COMA_MAX_N = 0
COMA_INSTANCE_WEIGHT = 1.0


def no_cleanup() -> CanonicalisationConfig:
    return CanonicalisationConfig.from_dict(dict.fromkeys(COMPONENTS, False))


class CanonicalComa(BaseMatcher):
    """Valentine COMA (schema + instances) run on canonicalised instance values."""

    def __init__(
        self,
        config: CanonicalisationConfig | None = None,
        max_n: int = COMA_MAX_N,
        delta: float = COMA_DELTA,
        threshold: float = COMA_THRESHOLD,
        instance_weight: float = COMA_INSTANCE_WEIGHT,
    ) -> None:
        if max_n < 0:
            raise ValueError("max_n must be >= 0")
        if not 0.0 <= delta <= 1.0:
            raise ValueError("delta must be in [0, 1]")
        if not 0.0 <= threshold <= 1.0:
            raise ValueError("threshold must be in [0, 1]")
        if instance_weight < 0:
            raise ValueError("instance_weight must be >= 0")
        self.config = config if config is not None else no_cleanup()
        self.max_n = int(max_n)
        self.delta = float(delta)
        self.threshold = float(threshold)
        self.instance_weight = float(instance_weight)
        self._match_details: dict[ColumnPair, dict[str, float]] = {}

    # ------------------------------------------------------------------ inputs

    def _canonical(self, instances: list[str]) -> list[str]:
        """Canonicalise each value; drop those that become empty, as COMA drops ''."""
        if not self.config.enabled():
            return instances
        out = []
        for value in instances:
            text = canonicalise_value(value, self.config)
            if text != "":
                out.append(text)
        return out

    def _graph(self, table: BaseTable) -> SchemaGraph:
        graph = SchemaGraph.from_table(table)
        columns = [
            SchemaElement(
                name=column.name,
                accession=column.accession,
                data_type=column.data_type,
                instances=self._canonical(column.instances),
            )
            for column in graph.columns
        ]
        return SchemaGraph(root=graph.root, columns=columns)

    # ---------------------------------------------------------------- matching

    def get_matches(self, source_input: BaseTable, target_input: BaseTable) -> dict[ColumnPair, float]:
        return self.get_matches_batch([source_input, target_input])

    def get_matches_batch(self, tables: list[BaseTable]) -> dict[ColumnPair, float]:
        """Match every table pair with one global TF-IDF corpus, as Valentine COMA does."""
        self._match_details = {}
        graphs = [(table, self._graph(table)) for table in tables]
        corpus = TfidfCorpus([
            column.instances for _, graph in graphs for column in graph.columns
        ])
        matches: dict[ColumnPair, float] = {}
        for (source, source_graph), (target, target_graph) in combinations(graphs, 2):
            matches.update(self._match_pair(source, source_graph, target, target_graph, corpus))
        return matches

    def _match_pair(
        self,
        source: BaseTable,
        source_graph: SchemaGraph,
        target: BaseTable,
        target_graph: SchemaGraph,
        corpus: TfidfCorpus,
    ) -> dict[ColumnPair, float]:
        complex_matchers = build_matchers(corpus, use_schema=True, use_instances=True)
        weights = [
            self.instance_weight if cm.name == "InstancesCM" else 1.0 for cm in complex_matchers
        ]
        sim_matrix: dict[tuple, float] = {}
        details: dict[tuple, dict[str, float]] = {}
        for e1 in source_graph.columns:
            for e2 in target_graph.columns:
                scores = []
                pair_details = {}
                for cm in complex_matchers:
                    score = cm.compute(e1, e2, source_graph, target_graph)
                    scores.append(score)
                    pair_details[cm.name] = score
                sim_matrix[(e1, e2)] = weighted(scores, weights)
                details[(e1, e2)] = pair_details

        selected = select_both_multiple(
            sim_matrix,
            source_graph.columns,
            target_graph.columns,
            max_n=self.max_n,
            delta=self.delta,
            threshold=self.threshold,
        )
        output: dict[ColumnPair, float] = {}
        for (e1, e2), sim in selected.items():
            match = Match(
                target_table_name=target.name,
                target_column_name=e2.name,
                source_table_name=source.name,
                source_column_name=e1.name,
                similarity=float(sim),
            ).to_dict
            output.update(match)
            self._match_details[next(iter(match))] = details[(e1, e2)]
        return output
