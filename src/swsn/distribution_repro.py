"""Reproduce Valentine's DistributionBased failures and record their coverage.

    python -m swsn.distribution_repro

DistributionBased is not in the M5 paired grid because it raises on non-numeric cluster
vertex names in this environment (docs/findings.md). Excluding a matcher silently would
be a lie about the comparison, so it is run separately at L0 on every declared pair and
the outcome — including the exact error — is written down.

The output is a coverage table, not a result: a matcher that succeeds on three pairs
cannot be compared with one that succeeds on twelve, and the denominator says so.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
from pathlib import Path

import pandas as pd

from .benchmark import run_pair
from .probe import load_protocol
from .registry import load_registry
from .schema_doc import SCHEMA_DIR, load_schema
from .tables import load_table

OUT = Path("evaluation/m5")
VERSION_PACKAGES = ("valentine", "pulp", "cbcbox", "pandas")


def _versions() -> dict[str, str | None]:
    out = {}
    for package in VERSION_PACKAGES:
        try:
            out[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            out[package] = None
    return out


def run(
    protocol_path: Path = Path("evaluation/m5/protocol.yaml"),
    registry_path: Path = Path("data/datasets.yaml"),
    schema_dir: Path = SCHEMA_DIR,
    seed: int = 42,
    out: Path = OUT,
) -> pd.DataFrame:
    protocol = load_protocol(protocol_path)
    registry = load_registry(registry_path)
    wanted = set(protocol.get("pairs") or [])
    max_rows = int((protocol.get("sampling") or {}).get("max_rows_per_table", 5000))

    frames = []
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
        frame = run_pair(
            dataset_id=pair.a.dataset,
            table_a=pair.a.table,
            table_b=pair.b.table,
            schema=schema,
            tables=tables,
            matcher_ids=["distribution_based"],
            levels=["L0"],
            max_rows=max_rows,
            seed=seed,
            join_key=pair.join_key,
            cumulative=False,
        )
        if frame.empty:
            continue
        frame["pair_id"] = pair.id
        frames.append(frame)
        print(f"[dist] {pair.id}: {frame.iloc[0]['status']}  {frame.iloc[0]['error'][:80]}")
    result = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    out.mkdir(parents=True, exist_ok=True)
    result.to_csv(out / "distribution_based.csv", index=False)
    summary = {
        "seed": seed,
        "versions": _versions(),
        "pairs_attempted": len(result),
        "pairs_ok": int((result["status"] == "ok").sum()),
        "pairs_error": int((result["status"] != "ok").sum()),
        "errors": result.loc[result["status"] != "ok", ["pair_id", "error"]].to_dict("records"),
    }
    (out / "distribution_based_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(f"[out ] {out / 'distribution_based.csv'}  ({len(result)} pairs)")
    return result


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
